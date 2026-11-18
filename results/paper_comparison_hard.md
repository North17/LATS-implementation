HumanEval pass@1 (%). Ours: 30 problems, run tag 'hard'.

| | Base LM | Reflexion | LATS | Reflexion gain | LATS gain |
|---|---|---|---|---|---|
| Ours: qwen2.5-coder:1.5b | 53.3 | 53.3 | 60.0 | +0.0 | +6.7 |
| Paper: GPT-3.5 | 46.9* | 68.1 | 83.8 | +21.2 | +36.9 |
| Paper: GPT-4 | 80.1 | 91.0 | 92.7 | +10.9 | +12.6 |

Ours solved: Base LM 16/30, Reflexion 16/30, LATS 18/30
Ours tokens/problem: Base LM 443, Reflexion 6,912, LATS 13,801
* GPT-3.5 has no Base LM row in the paper; CoT (46.9) is its simplest baseline.
