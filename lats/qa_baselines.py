"""HotPotQA baselines: ReAct (one trajectory) and Reflexion. Oracle setting: stop when right."""
from collections import Counter

from .diagnose import categorize_trajectory, qa_analysis_text
from .hotpotqa import START, exact_match, make_step
from .qa_actions import propose, reflect
from .reward import check_score


def react_episode(llm, problem, lessons, temperature, cfg):
    """One ReAct trajectory of at most max_depth steps. Returns (steps, answer or None)."""
    steps, state = [], START
    for _ in range(cfg.max_depth):
        thought, action, _ = propose(llm, problem["question"], steps, lessons, 1, temperature)[0]
        step, state = make_step(state, steps, thought, action)
        steps.append(step)
        if step["kind"] == "finish":
            return steps, step["answer"]
    return steps, None


def run_react(llm, problem, checks, cfg):
    """Base: one greedy trajectory (checks are reported only, never used)."""
    steps, answer = react_episode(llm, problem, [], 0.0, cfg)
    return {"answer": answer, "internal_ratio": check_score(answer, checks, problem, cfg) or 0.0,
            "iterations": 1, "nodes": len(steps), "actions": [s["action"] for s in steps]}


def run_reflexion_qa(llm, problem, checks, cfg):
    """Up to k trajectories; after each failure the model writes one sentence of
    advice, and the last two are shown in the next attempt."""
    error_reflection = getattr(cfg, "error_reflection", False)
    categories = Counter()
    lessons = []
    answer, steps = None, []
    it = 0
    for it in range(1, cfg.k + 1):
        steps, answer = react_episode(llm, problem, lessons[-2:], cfg.temperature if it > 1 else 0.0, cfg)
        if exact_match(answer, problem["answer"]):             # oracle
            break
        item = categorize_trajectory(steps, answer)
        categories[item["category"]] += 1
        lesson = reflect(llm, problem["question"], steps, qa_analysis_text(item) if error_reflection else "")
        if lesson not in lessons:
            lessons.append(lesson)
    return {"answer": answer, "internal_ratio": check_score(answer, checks, problem, cfg) or 0.0,
            "iterations": it, "nodes": it, "actions": [s["action"] for s in steps],
            "error_categories": dict(categories)}
