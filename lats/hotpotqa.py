"""HotPotQA and ReAct's Wikipedia environment.

Actions: Search[entity], Lookup[keyword], Finish[answer]. Oracle setting, as in the paper:
Finish reports whether the answer is right (exact match). Questions come from the dev set in a
fixed shuffled order; Wikipedia pages are cached in cache/wiki.json so reruns see the same text.
"""
import gzip
import json
import os
import random
import re
import string
import time
import urllib.parse
import urllib.request

ROOT = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(ROOT, "data", "hotpotqa_dev.json.gz")
SOURCE_URL = "http://curtis.ml.cmu.edu/datasets/hotpot/hotpot_dev_distractor_v1.json"
SEED = 0

API = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "lats-coursework/0.2 (college NLP project; https://github.com/North17/LATS-implementation)"
WIKI_CACHE = os.path.join(ROOT, "cache", "wiki.json")


# Data
RAW = os.path.join(ROOT, "data", "hotpot_dev_distractor_v1.json")     # optional manual download


def _download():
    if os.path.exists(RAW):
        with open(RAW, encoding="utf-8") as f:
            rows = json.load(f)
    else:
        print(f"Downloading HotPotQA dev set from {SOURCE_URL} (about 45 MB, once) ...")
        try:
            with urllib.request.urlopen(SOURCE_URL, timeout=600) as resp:
                rows = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            raise SystemExit(f"Could not download HotPotQA ({e}). Download {SOURCE_URL} "
                             f"in a browser, save it as {os.path.abspath(RAW)} and run again.")
    small = [{"id": r["_id"], "question": r["question"], "answer": r["answer"], "type": r["type"],
              "level": r["level"]} for r in rows]
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    with gzip.open(DATA, "wt", encoding="utf-8") as f:
        json.dump(small, f)
    print(f"Saved {len(small)} questions to {DATA}")


def load_problems(n=None, start=0):
    if not os.path.exists(DATA):
        _download()
    with gzip.open(DATA, "rt", encoding="utf-8") as f:
        rows = json.load(f)
    random.Random(SEED).shuffle(rows)
    probs = [{"task_id": f"HotPotQA/{i}", "question": r["question"].strip(), "answer": r["answer"],
              "type": r["type"], "hotpot_id": r["id"]} for i, r in enumerate(rows)][start:]
    return probs[:n] if n else probs


# Answers
_PUNCT = set(string.punctuation)


def normalise(s):
    """Lower case, no punctuation, no articles, single spaces (the HotPotQA EM normalisation)."""
    s = "".join(ch for ch in s.lower() if ch not in _PUNCT)
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def exact_match(pred, gold):
    return pred is not None and normalise(pred) == normalise(gold)


# Wikipedia
_cache = None                          # {"pages": {key: [title, text] | None}, "search": {key: [titles]}}
_new = {"pages": {}, "search": {}}     # entries fetched by this process and not saved yet
calls = {"wiki": 0}                    # network requests (cache hits are not counted)


def _load_cache():
    global _cache
    if _cache is None:
        if os.path.exists(WIKI_CACHE):
            try:
                with open(WIKI_CACHE, encoding="utf-8") as f:
                    _cache = json.load(f)
            except ValueError:         # caught mid-write by another run: start empty, merge on save
                _cache = {"pages": {}, "search": {}}
        else:
            _cache = {"pages": {}, "search": {}}
    return _cache


def save_wiki_cache():
    """Write newly fetched pages. Safe for parallel runs: only writes when something is new,
    merges with what other runs saved meanwhile, and replaces the file in one step."""
    if not (_new["pages"] or _new["search"]):
        return
    disk = {"pages": {}, "search": {}}
    if os.path.exists(WIKI_CACHE):
        try:
            with open(WIKI_CACHE, encoding="utf-8") as f:
                disk = json.load(f)
        except ValueError:             # half-written by another run: keep ours
            pass
    for part in ("pages", "search"):
        disk[part].update(_new[part])
        _cache[part].update(disk[part])
        _new[part].clear()
    os.makedirs(os.path.dirname(WIKI_CACHE), exist_ok=True)
    tmp = f"{WIKI_CACHE}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(disk, f)
    os.replace(tmp, WIKI_CACHE)


def _get(params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                calls["wiki"] += 1
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            last_err = e
            time.sleep(1 + attempt)
    # Not a missing page: a network problem. Raise, so run.py logs it and a rerun retries.
    raise RuntimeError(f"Wikipedia API unreachable ({type(last_err).__name__}: {last_err})")


def wiki_page(title):
    """(canonical title, plain text) or None if the page does not exist."""
    pages = _load_cache()["pages"]
    key = title.strip().lower()
    if key not in pages:
        d = _get({"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title})
        found = None
        for pg in d.get("query", {}).get("pages", {}).values():
            if "missing" not in pg and pg.get("extract"):
                found = [pg["title"], pg["extract"][:30000]]
        pages[key] = _new["pages"][key] = found
    return pages[key]


def wiki_search(query):
    results = _load_cache()["search"]
    key = query.strip().lower()
    if key not in results:
        d = _get({"action": "query", "list": "search", "srsearch": query, "srlimit": 5})
        results[key] = _new["search"][key] = [x["title"] for x in d.get("query", {}).get("search", [])]
    return results[key]


def split_sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.replace("\n", " ")) if s.strip()]


# Environment
ACTION_RE = re.compile(r"(Search|Lookup|Finish)\s*\[(.*?)\]", re.I | re.S)
START = (None, None, 0)                # (open page title, last lookup keyword, lookups done)


def env_step(state, action):
    """Run one action -> (observation, new_state, kind, answer).
    kind: search_ok, search_miss, lookup_ok, lookup_miss, finish or invalid."""
    title, keyword, count = state
    m = ACTION_RE.match(action) if action else None
    if not m:
        return "Invalid action. Use Search[entity], Lookup[keyword] or Finish[answer].", state, "invalid", None
    kind, arg = m.group(1).lower(), m.group(2).strip()
    if kind == "finish":
        return "Episode finished.", state, "finish", arg
    if kind == "search":
        page = wiki_page(arg)
        if page:
            return " ".join(split_sentences(page[1])[:5])[:450], (page[0], None, 0), "search_ok", None
        return f"Could not find [{arg}]. Similar: {wiki_search(arg)}", state, "search_miss", None
    # lookup
    if not title:
        return "No page is open. Search an entity first.", state, "lookup_miss", None
    page = wiki_page(title)
    hits = [s for s in split_sentences(page[1]) if arg.lower() in s.lower()] if page else []
    if keyword != arg:
        count = 0
    if not hits:
        return "No Results", (title, arg, 0), "lookup_miss", None
    if count >= len(hits):
        return "No More Results.", (title, arg, count), "lookup_miss", None
    return f"(Result {count + 1} / {len(hits)}) {hits[count]}"[:300], (title, arg, count + 1), "lookup_ok", None


def action_key(action):
    return normalise(action) if action else ""


def is_repeat(steps, action):
    """A repeated Search or Finish is a loop. A repeated Lookup is normal ReAct (it returns the
    next match), so it only counts as a loop once the same Lookup has run out of results."""
    if action is None:
        return False
    same = [s for s in steps if action_key(s["action"]) == action_key(action)]
    if not same:
        return False
    if action.lower().startswith("lookup"):
        return same[-1]["kind"] == "lookup_miss"
    return True


def make_step(state, steps, thought, action):
    """Run an action after `steps`; returns (step dict, new state)."""
    obs, new_state, kind, answer = env_step(state, action)
    step = {"thought": thought, "action": action or "(none)", "obs": obs, "kind": kind,
            "answer": answer, "repeat": is_repeat(steps, action)}
    return step, new_state
