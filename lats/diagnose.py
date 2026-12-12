"""Improvement 1: error-specific self-reflection.

Each failed test is sorted into syntax / runtime / timeout / logical (plus an "edge case" tag
when the error is specific to an empty, zero, negative, single, duplicate or None input), and
an [error analysis] block with hints is added to the reflection prompt. No extra LLM calls.
"""
import ast
import re
from collections import Counter

from .hotpotqa import normalise

SYNTAX = ("SyntaxError", "IndentationError", "TabError")
RUNTIME_HINTS = {
    "IndexError": "check index bounds, loop ranges and empty inputs",
    "KeyError": "check that a key exists before reading it (dict.get or an `in` check)",
    "TypeError": "check argument and return types, and that no value is None where one is needed",
    "ValueError": "check conversions (int(), float(), unpacking) and the values passed to them",
    "ZeroDivisionError": "guard against dividing by zero (empty inputs, zero counts)",
    "AttributeError": "check the object's type before calling its methods",
    "NameError": "a name is undefined: add the missing import or helper function",
    "UnboundLocalError": "a variable is used before it is assigned on some path",
    "RecursionError": "the recursion never reaches its base case: add or fix the base case",
}
TIMEOUT_HINT = "the program did not finish: look for an infinite loop or runaway recursion"
_EXCEPTION = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)|StopIteration)\b")


def _entry_call(test, entry):
    """The call to the function under test inside an assert, or None."""
    try:
        tree = ast.parse(test)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == entry:
            return node
    return None


def _expected(test):
    """Right-hand side of `assert ... == expected`, as source text, or None."""
    try:
        cmp = ast.parse(test).body[0].test
        if isinstance(cmp, ast.Compare) and isinstance(cmp.ops[0], ast.Eq):
            return ast.unparse(cmp.comparators[0])
    except Exception:
        pass
    return None


def edge_reasons(test, entry):
    """Why the inputs of a test look like an edge case (empty list if they don't)."""
    call = _entry_call(test, entry)
    if call is None:
        return []
    reasons = []
    for arg in call.args:
        try:
            v = ast.literal_eval(arg)
        except Exception:
            continue
        if v is None:
            reasons.append("None input")
        elif isinstance(v, bool):
            continue
        elif isinstance(v, (int, float)):
            if v == 0:
                reasons.append("zero")
            elif v < 0:
                reasons.append("negative number")
        elif isinstance(v, (str, list, tuple, dict, set)):
            if len(v) == 0:
                reasons.append("empty input")
            elif len(v) == 1 and not isinstance(v, str):
                reasons.append("single element")
            elif isinstance(v, (list, tuple)):
                try:
                    if len(set(v)) < len(v):
                        reasons.append("duplicates")
                except TypeError:
                    pass
    return list(dict.fromkeys(reasons))


def categorize(failed, entry):
    """failed = run_tests(...)["failed"]: [(test, output), ...] -> one dict per failure."""
    items = []
    for test, output in failed:
        out = str(output)
        m = _EXCEPTION.match(out)
        if out == "Timeout":
            cat, exc = "timeout", None
        elif m:
            exc = m.group(1)
            cat = "syntax" if exc in SYNTAX else "runtime"
        else:                          # a wrong value, or a failed non-== assert
            cat, exc = "logical", None
        items.append({"test": test, "output": out, "category": cat, "exception": exc,
                      "edge": edge_reasons(test, entry)})
    return items


def edge_failures(items):
    """Failures that are specific to an edge-case input. Not counted: syntax errors and
    timeouts, and errors that non-edge tests hit too (e.g. a missing import breaks every test)."""
    general = {it["output"] for it in items if not it["edge"] and it["category"] != "logical"}
    return [it for it in items if it["edge"] and it["category"] in ("logical", "runtime")
            and it["output"] not in general]


def tally(counter, items):
    """Add the categories of one reflection's failures to a running Counter."""
    for it in items:
        counter[it["category"]] += 1
    counter["edge case"] += len(edge_failures(items))


def analysis_text(items, max_lines=6):
    """The [error analysis] block for the reflection prompt."""
    if not items:
        return ""
    lines, seen_outputs = [], set()
    for it in items:
        if len(lines) >= max_lines:
            break
        cat, out, test = it["category"], it["output"], it["test"]
        if cat in ("syntax", "runtime", "timeout") and out in seen_outputs:
            continue                   # e.g. one compile error repeated for every test
        seen_outputs.add(out)
        if cat == "syntax":
            lines.append(f"- Syntax error: {out}. The code does not compile; fix this before anything else.")
        elif cat == "runtime":
            hint = RUNTIME_HINTS.get(it["exception"], "find which input triggers it and handle that case")
            lines.append(f"- Runtime error on `{test}`: {out} -> {hint}.")
        elif cat == "timeout":
            lines.append(f"- Timeout on `{test}`: {TIMEOUT_HINT}.")
        else:
            exp = _expected(test)
            got = "" if out == "AssertionError" else f" returned {out}"
            want = f", expected {exp}" if exp is not None and got else ""
            lines.append(f"- Wrong output on `{test}`:{got}{want}. The code runs, so the logic is wrong "
                         f"for this input.")
    edges = [f"`{it['test']}` ({', '.join(it['edge'])})" for it in edge_failures(items)][:3]
    if edges:
        lines.append("- Edge cases among the failures: " + "; ".join(edges)
                     + ". Make sure these special inputs are handled.")
    counts = Counter(it["category"] for it in items)
    head = ", ".join(f"{n} {c}" for c, n in counts.most_common())
    return (f"[error analysis] ({len(items)} failing test{'s' if len(items) > 1 else ''}: {head}):\n" + "\n".join(lines)
            + "\nBase your reflection on these specific errors.")


# HotPotQA: one category and hint per failed trajectory.

QA_HINTS = {
    "invalid_action": "Every step must end with exactly one action written as Search[entity], "
                      "Lookup[keyword] or Finish[answer].",
    "search_miss": "A Search found no page. Use the exact Wikipedia title (try the suggested similar "
                   "entities) and search one short entity at a time.",
    "lookup_miss": "Lookup only works on the page that is currently open and needs a keyword that appears "
                   "in it; search the right page first or use a shorter keyword.",
    "loop": "You repeated the same action. Never repeat an action; change the entity or keyword, or "
            "finish with the best supported answer.",
    "ungrounded_answer": "The answer was not found in any retrieved text. Retrieve evidence for the answer "
                         "before finishing instead of answering from memory.",
    "answer_format": "The answer was too long. Finish with just the entity, number, date or yes/no that "
                     "the question asks for.",
    "wrong_answer": "The answer appeared in the retrieved text but is incorrect, so a wrong entity or "
                    "relation was probably used. Re-read the question and check which entity and which "
                    "relation it asks about.",
    "step_limit": "No answer was given within the step limit. Plan the shortest path: identify the "
                  "entities, search each once, and finish as soon as the evidence is enough.",
}
QA_CATEGORIES = list(QA_HINTS)


def categorize_trajectory(steps, answer):
    """A failed HotPotQA trajectory -> {"category", "details"}."""
    kinds = [s["kind"] for s in steps]
    n_invalid, n_search, n_lookup = kinds.count("invalid"), kinds.count("search_miss"), kinds.count("lookup_miss")
    n_repeat = sum(bool(s["repeat"]) for s in steps)
    seen = normalise(" ".join(s["obs"] for s in steps))
    if answer is not None:
        if len(answer.split()) > 8:
            cat, d = "answer_format", f"the final answer '{answer[:60]}' is too long"
        elif normalise(answer) not in ("yes", "no") and normalise(answer) not in seen:
            cat, d = "ungrounded_answer", f"the final answer '{answer}' appears in none of the retrieved text"
        else:
            cat, d = "wrong_answer", f"the final answer '{answer}' was marked incorrect"
    elif n_repeat >= 2:
        cat, d = "loop", "no answer was given and actions were repeated"
    elif n_invalid >= 2:
        cat, d = "invalid_action", "no answer was given and several actions were malformed"
    elif n_search >= 2:
        cat, d = "search_miss", "no answer was given and several searches found no page"
    elif n_lookup >= 2:
        cat, d = "lookup_miss", "no answer was given and several lookups failed"
    else:
        cat, d = "step_limit", "no answer was given within the step limit"
    details = (f"{d}; events: {n_search} failed search(es), {n_lookup} failed lookup(s), "
               f"{n_invalid} invalid action(s), {n_repeat} repeated action(s)")
    return {"category": cat, "details": details}


def qa_analysis_text(item):
    """The diagnosis line added to the HotPotQA reflection prompt (--error-reflection)."""
    return f"Diagnosis: {item['category']}: {item['details']}. Hint: {QA_HINTS[item['category']]}"
