"""LATS for HotPotQA. Node = trajectory so far; action = next Thought + Action.

Each iteration: select (UCT) -> expand n steps -> value them -> simulate to Finish or the depth
limit -> oracle reward -> reflect -> backpropagate. Value V = lam * LM + (1 - lam) * SC; with
answer checks, answer nodes get V = (1 - mu) * V + mu * checks.
"""
import math
from collections import Counter

from .diagnose import categorize_trajectory, qa_analysis_text
from .hotpotqa import START, exact_match, make_step
from .qa_actions import lm_value, propose, reflect
from .reward import check_score


class Node:
    _ids = 0

    def __init__(self, parent=None, step=None, state=START, max_depth=5):
        Node._ids += 1
        self.id = Node._ids
        self.parent, self.step, self.state = parent, step, state
        self.depth = 0 if parent is None else parent.depth + 1
        self.children = []
        self.visits = 1                # N(s), starts at 1 as in the paper's pseudocode
        self.value = 0.0               # V(s)
        self.expanded = False
        self.dead = False              # fully explored: never selected again
        self.terminal = step is not None and (step["kind"] == "finish" or self.depth >= max_depth)
        self.reflection = None

    def steps(self):
        node, out = self, []
        while node.parent is not None:
            out.append(node.step)
            node = node.parent
        return out[::-1]

    def uct(self, w):
        """UCT(s) = V(s) + w * sqrt(ln N(parent) / N(s))"""
        return self.value + w * math.sqrt(math.log(self.parent.visits) / self.visits)

    def to_dict(self):
        return {"id": self.id, "depth": self.depth, "action": self.step["action"] if self.step else "(question)",
                "value": round(self.value, 3), "visits": self.visits, "reflection": self.reflection,
                "children": [c.to_dict() for c in self.children]}


def count_nodes(node):
    return 1 + sum(count_nodes(c) for c in node.children)


def _quiet(*args, **kwargs):
    pass


def run_lats_qa(llm, problem, checks, cfg, log=_quiet):
    """cfg: k, n, w, max_depth, temperature, lam, mu and the improvement flags.
    log=print traces the search."""
    error_reflection = getattr(cfg, "error_reflection", False)
    question = problem["question"]
    categories = Counter()
    memory = []                        # reflections from failed trajectories
    lm_cache = {}
    root = Node(max_depth=cfg.max_depth)
    answer, checked = None, 0

    def value(child, sc):
        key = tuple(s["action"] for s in child.steps())
        if key not in lm_cache:
            lm_cache[key] = lm_value(llm, question, child.steps())
        v = cfg.lam * lm_cache[key] + (1 - cfg.lam) * sc
        if checks and child.step["kind"] == "finish":
            v = (1 - cfg.mu) * v + cfg.mu * check_score(child.step["answer"], checks, problem, cfg)
        return v

    def expand(node):
        node.expanded = True
        steps = node.steps()
        for thought, action, sc in propose(llm, question, steps, memory[-2:], cfg.n, cfg.temperature):
            step, state = make_step(node.state, steps, thought, action)
            child = Node(node, step, state, cfg.max_depth)
            child.value = value(child, sc)
            node.children.append(child)
            log(f"  child #{child.id} {step['action']}  V={child.value:.2f} (sc {sc:.2f})")

    def mark_dead(node):
        node.dead = True
        p = node.parent
        while p is not None and p.expanded and all(c.dead for c in p.children):
            p.dead = True
            p = p.parent

    node = root
    for it in range(1, cfg.k + 1):
        if root.dead:                  # every trajectory explored
            break
        log(f"\n--- trajectory {it}/{cfg.k} ---")
        # 1. Selection: follow the highest-UCT live child
        node = root
        while node.expanded and not node.terminal and not node.dead:
            node = max((c for c in node.children if not c.dead), key=lambda c: c.uct(cfg.w))
        log(f"select  #{node.id} (depth {node.depth}, V={node.value:.2f}, N={node.visits})")

        # 2-4. Expansion, evaluation and simulation: expand, move to the best child, repeat
        while not node.terminal:
            expand(node)
            node = max(node.children, key=lambda c: c.value)

        # 5. Oracle reward for the whole trajectory
        steps = node.steps()
        answer = node.step["answer"] if node.step["kind"] == "finish" else None
        checked += 1
        if exact_match(answer, problem["answer"]):
            log(f"answer '{answer}' is correct, stopping")
            break
        reward = 0.0

        # 6. Reflection on the failure (memory for later expansions)
        item = categorize_trajectory(steps, answer)
        categories[item["category"]] += 1
        node.reflection = reflect(llm, question, steps, qa_analysis_text(item) if error_reflection else "")
        memory.append(node.reflection)
        log(f"answer '{answer}' is wrong ({item['category']}); reflect: {node.reflection[:120]}")

        # 7. Backpropagation: V <- V + (r - V) / N up to the root
        mark_dead(node)
        n = node
        while n is not None:
            n.visits += 1
            n.value += (reward - n.value) / n.visits
            n = n.parent

    return {"answer": answer, "internal_ratio": check_score(answer, checks, problem, cfg) or 0.0,
            "iterations": checked, "nodes": count_nodes(root) - 1,
            "actions": [s["action"] for s in node.steps()],
            "tree": root.to_dict(), "error_categories": dict(categories)}
