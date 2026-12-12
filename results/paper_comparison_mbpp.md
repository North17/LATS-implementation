MBPP pass@1 (%). Ours: 30 problems, run tag 'mbpp'.

| | Base LM | Reflexion | LATS | Reflexion gain | LATS gain |
|---|---|---|---|---|---|
| Ours: qwen2.5-coder:1.5b | 53.3 | 50.0 | 53.3 | -3.3 | +0.0 |
| Paper: GPT-3.5 | 54.9* | 70.0 | 81.1 | +15.1 | +26.2 |

Ours solved: Base LM 16/30, Reflexion 15/30, LATS 16/30
Ours tokens/problem: Base LM 261, Reflexion 6,557, LATS 12,023
* GPT-3.5 has no Base LM row in the paper; CoT (54.9) is its simplest baseline.
