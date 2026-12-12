"""Download the HotPotQA dev set from Hugging Face (the original server is offline).

  pip install pyarrow     (optional: one Parquet download instead of ~75 API requests)
  python get_hotpotqa.py
Saves data/hotpotqa_dev.json.gz (id, question, answer, type, level). Reruns resume.
"""
import gzip
import json
import os
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "hotpotqa_dev.json.gz")
PARTIAL = os.path.join(ROOT, "data", "hotpotqa_rows.partial.json")
DATASET = "hotpotqa/hotpot_qa"
FIELDS = ["id", "question", "answer", "type", "level"]
HEADERS = {"User-Agent": "lats-course-project"}
PARQUET_LISTS = [f"https://huggingface.co/api/datasets/{DATASET}/parquet/distractor/validation",
                 f"https://datasets-server.huggingface.co/parquet?dataset={DATASET}"]
ROWS_API = "https://datasets-server.huggingface.co/rows"
PAGE = 100


def get(url, binary=False, attempts=8):
    """GET with patience: waits on 429/5xx (Retry-After if given, else 2, 4, 8 ... up to 120 s)."""
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=120) as r:
                data = r.read()
                return data if binary else json.loads(data.decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
            wait = e.headers.get("Retry-After") if e.headers else None
            wait = int(wait) if wait and wait.isdigit() else min(2 ** (attempt + 1), 120)
        except urllib.error.URLError:
            if attempt == attempts - 1:
                raise
            wait = min(2 ** (attempt + 1), 120)
        print(f"  (Hugging Face says wait; retrying in {wait} s)")
        time.sleep(wait)


def save(rows):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        json.dump(rows, f)
    print(f"Saved {len(rows)} questions to {OUT}")


def parquet_urls():
    for url in PARQUET_LISTS:
        try:
            listing = get(url, attempts=4)
        except Exception as e:
            print(f"  could not list Parquet files at {url.split('/')[2]} ({e})")
            continue
        if isinstance(listing, list):                       # Hub API: a list of URLs
            return sorted(listing)
        files = [f for f in listing.get("parquet_files", [])
                 if f.get("config") == "distractor" and f.get("split") == "validation"]
        if files:
            return [f["url"] for f in sorted(files, key=lambda f: f["filename"])]
    return []


def via_parquet():
    import pyarrow.parquet as pq
    urls = parquet_urls()
    if not urls:
        return None
    rows = []
    for i, url in enumerate(urls):
        print(f"Downloading Parquet file {i + 1}/{len(urls)} ...")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "part.parquet")
            with open(path, "wb") as f:
                f.write(get(url, binary=True))
            rows += pq.read_table(path, columns=FIELDS).to_pylist()
    return rows


def via_rows_api():
    done = json.load(open(PARTIAL, encoding="utf-8")) if os.path.exists(PARTIAL) else {}
    total = None
    offset = 0
    while total is None or offset < total:
        if str(offset) in done and total is not None:
            offset += PAGE
            continue
        q = urllib.parse.urlencode({"dataset": DATASET, "config": "distractor",
                                    "split": "validation", "offset": offset, "length": PAGE})
        page = get(f"{ROWS_API}?{q}")
        total = page["num_rows_total"]
        done[str(offset)] = [[r["row_idx"], {k: r["row"][k] for k in FIELDS}] for r in page["rows"]]
        with open(PARTIAL, "w", encoding="utf-8") as f:     # resume point
            json.dump(done, f)
        print(f"  {min(offset + PAGE, total)}/{total}", end="\r")
        offset += PAGE
        time.sleep(1.5)                                     # stay under the rate limit
    rows = dict(item for page in done.values() for item in map(tuple, page))
    if sorted(rows) != list(range(total)):
        raise SystemExit(f"Got {len(rows)} of {total} rows; run again.")
    return [rows[i] for i in range(total)]


def main():
    if os.path.exists(OUT):
        print(f"{OUT} already exists; delete it to download again.")
        return
    rows = None
    try:
        import pyarrow  # noqa: F401
        rows = via_parquet()
    except ImportError:
        print("pyarrow not installed (pip install pyarrow): using the slower row-by-row download.")
    if not rows:
        print("Downloading through the dataset viewer API (about 75 requests, a few minutes) ...")
        rows = via_rows_api()
    rows = [{k: r[k] for k in FIELDS} for r in rows]
    if len(rows) < 7000:
        raise SystemExit(f"Only {len(rows)} questions downloaded; expected 7405. Run again.")
    save(rows)
    if os.path.exists(PARTIAL):
        os.remove(PARTIAL)


if __name__ == "__main__":
    main()
