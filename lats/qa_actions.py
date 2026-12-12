"""The LLM calls the HotPotQA methods are built from (prompts in qa_prompts.py):
propose next steps, judge a step (value function), reflect on a failure, answer closed-book."""
import math
import re
from collections import Counter, OrderedDict

from . import qa_prompts as P
from .hotpotqa import ACTION_RE, action_key


def trajectory_text(steps):
    return "".join(f"Thought {i + 1}: {s['thought']}\nAction {i + 1}: {s['action']}\n"
                   f"Observation {i + 1}: {s['obs']}\n" for i, s in enumerate(steps))


def lessons_block(lessons):
    if not lessons:
        return ""
    return ("Lessons from earlier failed attempts on this question (use them):\n"
            + "\n".join(f"- {l}" for l in lessons) + "\n\n")


def parse_step(text):
    """Model continuation -> (thought, action or None)."""
    m = ACTION_RE.search(text)
    if not m:
        return text.strip().split("\nAction")[0].strip(), None
    thought = re.sub(r"(?i)\s*action\s*\d*\s*:?\s*$", "", text[:m.start()]).strip()
    return thought, f"{m.group(1).capitalize()}[{m.group(2).strip()}]"


def propose(llm, question, steps, lessons, n, temperature, max_tokens=70):
    """n sampled next steps. Returns [(thought, action, sc)], one per distinct action, where
    sc = the share of the n samples that chose this action (the paper's self-consistency score)."""
    prompt = (P.REACT_HEAD + lessons_block(lessons) + f"Question: {question}\n"
              + trajectory_text(steps) + f"Thought {len(steps) + 1}:")
    counts, first = Counter(), OrderedDict()
    for _ in range(n):
        text, _ = llm.complete(prompt, temperature=temperature, max_tokens=max_tokens, stop=["Observation"])
        thought, action = parse_step(text)
        key = action_key(action)
        counts[key] += 1
        first.setdefault(key, (thought, action))
    return [(thought, action, counts[key] / n) for key, (thought, action) in first.items()]


VERDICTS = {"good": 1.0, "maybe": 0.5, "bad": 0.0}


def lm_value(llm, question, steps):
    """LM value of the latest step: P(good) + 0.5 * P(maybe), from the first
    token's log probabilities (or the generated word if there are none)."""
    traj = "".join(f"Action {i + 1}: {s['action']}\nObservation {i + 1}: {s['obs'][:200]}\n"
                   for i, s in enumerate(steps))
    prompt = P.VALUE_SHOTS + f"Question: {question}\n{traj}Verdict:"
    text, logprobs = llm.complete(prompt, temperature=0.0, max_tokens=2, top_logprobs=10)
    probs = {}
    if logprobs:
        for alt in logprobs[0].get("top_logprobs") or []:
            word = alt.get("token", "").strip().lower()
            if word in VERDICTS:
                probs[word] = probs.get(word, 0.0) + math.exp(alt.get("logprob", -100.0))
    if probs:
        total = sum(probs.values())
        return sum(VERDICTS[w] * p for w, p in probs.items()) / total
    words = text.strip().lower().split()
    return VERDICTS.get(words[0].strip(".,") if words else "", 0.5)


def reflect(llm, question, steps, analysis="", max_tokens=50):
    """One sentence of advice after a failed trajectory. analysis: the diagnosis line from
    diagnose.qa_analysis_text (improvement 1), or empty for the paper's generic reflection."""
    traj = "".join(f"Action {i + 1}: {s['action']}\nObservation {i + 1}: {s['obs'][:120]}\n"
                   for i, s in enumerate(steps))
    prompt = P.REFL_HEAD + f"Question: {question}\nAttempt:\n{traj}Result: FAIL\n"
    if analysis:
        prompt += analysis + "\n"
    prompt += "Advice:"
    text, _ = llm.complete(prompt, temperature=0.3, max_tokens=max_tokens)
    text = text.strip().split("\n")[0].strip()
    return text or "Search one entity at a time and check the evidence before finishing."


def cot_answer(llm, question, temperature=0.0):
    """Closed-book answer (no Wikipedia), or None if the model gives no Finish[...]."""
    text, _ = llm.complete(P.COT.format(q=question), temperature=temperature, max_tokens=60,
                           stop=["\nQuestion:"])
    m = ACTION_RE.search(text)
    return m.group(2).strip() if m and m.group(1).lower() == "finish" else None
