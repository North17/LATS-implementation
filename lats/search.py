"""LATS for programs. Node = a program; each iteration: select -> reflect -> expand ->
evaluate -> backpropagate (no simulation: every action is a full program).
"""
import math
from collections import Counter

from .actions import generate_initial, self_reflect, improve, normalise
from .diagnose import categorize, tally, analysis_text
from .reward import evaluate


class Node:
    _ids = 0

    def __init__(self, code, test_result, parent=None):
        Node._ids += 1
        self.id = Node._ids
        self.code = code
        self.feedback = test_result["feedback"]
        self.failed = test_result["failed"]
        self.reward = test_result["ratio"]
        self.parent = parent
        self.children = []
        self.depth = 0 if parent is None else parent.depth + 1
        self.visits = 1                # N(s)
        self.value = self.reward       # V(s)
        self.reflection = None

    def uct(self, w):
        """UCT(s) = V(s) + w * sqrt(ln N(parent) / N(s))"""
        if self.parent is None:
            return self.value
        return self.value + w * math.sqrt(math.log(max(self.parent.visits, 1)) / self.visits)

    def path_reflections(self):
        """Ancestors' reflections, oldest first (memory for expansion)."""
        out, n = [], self.parent
        while n is not None:
            if n.reflection:
                out.append(n.reflection)
            n = n.parent
        return out[::-1]

    def to_dict(self):
        return {"id": self.id, "depth": self.depth, "reward": round(self.reward, 3),
                "value": round(self.value, 3), "visits": self.visits,
                "reflection": self.reflection,
                "children": [c.to_dict() for c in self.children]}


def all_nodes(root):
    stack, out = [root], []
    while stack:
        n = stack.pop()
        out.append(n)
        stack.extend(n.children)
    return out


def pick_answer(root):
    """Highest internal pass rate; ties go to the shallowest node."""
    return max(all_nodes(root), key=lambda n: (n.reward, -n.depth, n.value))


def _quiet(*args, **kwargs):
    pass


def run_lats(llm, problem, tests, cfg, log=_quiet):
    """cfg: k, n, w, max_depth, temperature; optional error_reflection (improvement 1),
    weighted_reward + doc_weight (improvement 3). Pass log=print to trace the search."""
    error_reflection = getattr(cfg, "error_reflection", False)
    categories = Counter()             # failure categories seen when reflecting
    root_code = generate_initial(llm, problem)
    root = Node(root_code, evaluate(root_code, tests, problem, cfg))
    seen = {normalise(root_code): root}
    log(f"root  #{root.id}: first attempt passes {root.reward:.2f} of internal tests")
    trace = [root.code]                # answer LATS would give after each iteration

    it = 0
    if root.reward < 1.0:
        for it in range(1, cfg.k + 1):
            log(f"\n--- iteration {it}/{cfg.k} ---")

            # 1. Selection: follow the highest-UCT child down to a leaf
            node = root
            while node.children:
                node = max(node.children, key=lambda c: c.uct(cfg.w))
            if node.depth >= cfg.max_depth:
                node = max((n for n in all_nodes(root) if n.depth < cfg.max_depth),
                           key=lambda n: n.value)
            log(f"select  #{node.id} (depth {node.depth}, V={node.value:.2f}, N={node.visits})")

            # 2. Reflection on why the selected program fails
            if node.reflection is None:
                items = categorize(node.failed, problem["entry_point"])
                tally(categories, items)
                analysis = analysis_text(items) if error_reflection else ""
                if analysis:
                    log("diagnose  " + analysis.splitlines()[0])
                node.reflection = self_reflect(llm, problem, node.code, node.feedback, analysis)
            memory = "\n".join(node.path_reflections()[-2:])
            log(f"reflect  {node.reflection[:160].replace(chr(10), ' ')}...")

            # 3. Expansion: sample n improved programs
            samples = [improve(llm, problem, node.code, node.feedback, node.reflection,
                               memory, temperature=cfg.temperature) for _ in range(cfg.n)]

            # 4. Evaluation on the internal tests (duplicates are skipped)
            new_children = []
            for s in samples:
                key = normalise(s)
                if key in seen:
                    log(f"  child  duplicate of #{seen[key].id}, skipped")
                    continue
                child = Node(s, evaluate(s, tests, problem, cfg), parent=node)
                seen[key] = child
                node.children.append(child)
                new_children.append(child)
                log(f"  child #{child.id}: reward {child.reward:.2f}")

            if any(c.reward == 1.0 for c in new_children):
                log("solved: a child passes all internal tests, stopping early")
                trace.append(pick_answer(root).code)
                break

            # 5. Backpropagation: V <- (V * (N - 1) + r) / N up to the root
            r = max((c.value for c in new_children), default=0.0)
            if not new_children:           # all duplicates: small penalty
                r = node.value * 0.5
            n = node
            while n is not None:
                n.visits += 1
                n.value = (n.value * (n.visits - 1) + r) / n.visits
                n = n.parent
            log(f"backprop  r={r:.2f} from #{node.id} up to the root")
            trace.append(pick_answer(root).code)

    nodes = all_nodes(root)
    best = pick_answer(root)
    log(f"\nreturn  #{best.id} (reward {best.reward:.2f}, depth {best.depth}) "
        f"out of {len(nodes)} programs")
    return {"code": best.code, "internal_ratio": best.reward, "iterations": it,
            "nodes": len(nodes), "tree": root.to_dict(), "trace": trace,
            "error_categories": dict(categories)}
