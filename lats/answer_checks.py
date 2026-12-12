"""Answer checks: the HotPotQA version of internal tests, and improvement 2 for them.

A check is a rule the answer must pass, evaluated by code: YES_NO, NUMBER, YEAR, DATE,
ONE_OF[a | b], CONTAINS[word], NOT[text], MAX_WORDS[n], CAPITALISED.
Trusted checks are read off the question ("..., A or B?" -> ONE_OF, "How many" -> NUMBER) and
play the role of docstring examples; the LM writes the rest, like model-written asserts.
filter_checks drops a model-written check that contradicts a trusted one, or that no sampled
closed-book answer passes while one passes >= 60% of the others. Gold answers are never used.
"""
import re

from . import qa_prompts as P
from .hotpotqa import normalise
from .qa_actions import cot_answer

NAMES = ("YES_NO", "NUMBER", "YEAR", "DATE", "ONE_OF", "CONTAINS", "NOT", "MAX_WORDS", "CAPITALISED")
NEEDS_ARG = ("ONE_OF", "CONTAINS", "NOT", "MAX_WORDS")
NUMBER_WORDS = set("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
                   "fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty hundred thousand "
                   "million".split())
MONTHS = set("january february march april may june july august september october november december".split())
AUX = ("is", "are", "was", "were", "do", "does", "did", "can", "could", "has", "have", "had", "will", "would")
WH = ("which", "who", "whom", "whose", "what")


def split_check(check):
    m = re.fullmatch(r"([A-Z_]+)(?:\[(.*)\])?", check)
    return m.group(1), (m.group(2) or "")


def parse_check(line):
    """One line written by the model -> a check, or None if it is not in the check language."""
    m = re.fullmatch(r"\s*(?:[-*\d.)]+\s*)?([A-Za-z_]+)\s*(?:\[(.*)\])?\s*", line)
    if not m:
        return None
    name, arg = m.group(1).upper(), (m.group(2) or "").strip()
    if name not in NAMES or (name in NEEDS_ARG and not arg):
        return None
    if name == "MAX_WORDS" and not arg.isdigit():
        return None
    if name == "ONE_OF":
        arg = " | ".join(o.strip() for o in arg.split("|") if o.strip())
    return f"{name}[{arg}]" if name in NEEDS_ARG else name


def _same(a, b):
    """Loose match of normalised strings: equal, or one contains the other (3+ characters)."""
    return bool(a and b) and (a == b or (min(len(a), len(b)) >= 3 and (a in b or b in a)))


def passes(check, answer):
    """Does `answer` pass `check`? No answer passes no check."""
    if not answer:
        return False
    name, arg = split_check(check)
    a = normalise(answer)
    if name == "YES_NO":
        return a in ("yes", "no")
    if name == "NUMBER":
        return bool(re.search(r"\d", answer)) or any(w in NUMBER_WORDS for w in a.split())
    if name == "YEAR":
        return bool(re.search(r"\b(1\d{3}|20\d{2})\b", answer))
    if name == "DATE":
        return passes("YEAR", answer) or any(w in MONTHS for w in a.split())
    if name == "ONE_OF":
        return any(_same(a, normalise(o)) for o in arg.split("|"))
    if name == "CONTAINS":
        return normalise(arg) in a
    if name == "NOT":
        return not _same(a, normalise(arg))
    if name == "MAX_WORDS":
        return len(answer.split()) <= int(arg)
    if name == "CAPITALISED":
        return a not in ("yes", "no") and any(w[:1].isupper() for w in answer.split())
    return False


def trusted_checks(question):
    """Checks read off the question by code: the 'provided tests' of HotPotQA."""
    text = question.strip().rstrip("?").strip()
    low = text.lower()
    first = low.split()[0] if low else ""
    out = []
    m = re.search(r",\s*([^,]+?)\s+or\s+([^,]+)$", text)            # "Which X ..., A or B?"
    if first in WH and m:
        out.append(f"ONE_OF[{m.group(1).strip()} | {m.group(2).strip()}]")
    elif first in AUX and " or " not in low:                           # "Were A and B ...?"
        out.append("YES_NO")
    if low.startswith("how many"):
        out.append("NUMBER")
    if re.match(r"(in )?(what|which) year", low):
        out.append("YEAR")
    elif first == "when":
        out.append("DATE")
    return out


def get_checks(llm, problem, n_checks=4, cache=None):
    """Trusted checks + up to n model-written checks. Cached (like get_internal_tests), so every
    method sees exactly the same checks."""
    key = f"{problem['task_id']}|checks|{n_checks}"
    if cache is not None and key in cache:
        return cache[key]
    trusted = trusted_checks(problem["question"])
    reply, _ = llm.complete(P.CHECK_PROMPT.format(q=problem["question"]), temperature=0.0,
                            max_tokens=60, stop=["\nQuestion"])
    written = []
    for line in reply.splitlines():
        c = parse_check(line)
        if c and c not in written and c not in trusted:
            written.append(c)
    checks = trusted + written[:n_checks]
    if cache is not None:
        cache[key] = checks
    return checks


# Improvement 2
CLASHES = {("NUMBER", "YES_NO"), ("YEAR", "YES_NO"), ("DATE", "YES_NO"), ("NUMBER", "CAPITALISED")}


def contradicts(check, trusted):
    """Rule 1: the check conflicts with a trusted check."""
    name = split_check(check)[0]
    for t in trusted:
        tname, targ = split_check(t)
        if tname == "YES_NO":
            allowed = ["yes", "no"]
        elif tname == "ONE_OF":
            allowed = [o.strip() for o in targ.split("|")]
        else:
            allowed = None
        if allowed is not None and not any(passes(check, a) for a in allowed):
            return True                    # fails every answer the question allows
        if (tname, name) in CLASHES:
            return True
    return False


def filter_checks(llm, problem, checks, m=3, temperature=0.8):
    """Same interface as filtering.filter_tests: returns (kept, dropped),
    dropped = [{"test": check, "reason": ...}]. Trusted checks are never dropped."""
    trusted = trusted_checks(problem["question"])
    written = [c for c in checks if c not in trusted]

    # Rule 1: contradiction with a trusted check
    kept, dropped = [], []
    for c in written:
        if contradicts(c, trusted):
            dropped.append({"test": c, "reason": "contradicts question"})
        else:
            kept.append(c)

    # Rule 2: consensus over m sampled closed-book answers
    answers = [cot_answer(llm, problem["question"], temperature) for _ in range(m)]
    pool = trusted + kept
    final = []
    for c in kept:
        others = [x for x in pool if x != c]
        nobody_passes = not any(passes(c, a) for a in answers)
        strong_sample = bool(others) and any(
            sum(passes(x, a) for x in others) / len(others) >= 0.6 for a in answers)
        if nobody_passes and strong_sample:
            dropped.append({"test": c, "reason": f"failed by all {m} samples"})
        else:
            final.append(c)

    if not trusted and not final:          # never leave a question without checks
        return checks, []
    return trusted + final, dropped
