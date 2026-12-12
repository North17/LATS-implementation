# HotPotQA answer checks: 30 questions, qwen2.5:3b

A check is wrong if the gold answer fails it (the agent never sees the gold answer).

| | Checks | Wrong |
|---|---|---|
| Trusted (from the question) | 4 | 0 (0%) |
| Model-written | 81 | 32 (40%) |

Questions with at least one trusted check: 4/30.


## Improvement 2: check filtering

Dropped 15 checks, 14 truly wrong (93%). Wrong model-written checks left: 18 of 32.

| Reason | Dropped | Truly wrong |
|---|---|---|
| failed by all 3 samples | 15 | 14 |

| Question | Check | Reason | Truly wrong | Gold |
|---|---|---|---|---|
| HotPotQA/3 | `ONE_OF[Carlos Tevez | Lionel Messi]` | failed by all 3 samples | yes | Claudio Javier López |
| HotPotQA/7 | `ONE_OF[Basketball | Handball]` | failed by all 3 samples | yes | football |
| HotPotQA/8 | `ONE_OF[Damon Stoudamire's cousin | Damon Stoudamire's cousin's name]` | failed by all 3 samples | yes | Terrence Jones |
| HotPotQA/11 | `CONTAINS[nick]` | failed by all 3 samples | yes | an American football quarterback |
| HotPotQA/12 | `CAPITALISED` | failed by all 3 samples | yes | tennis |
| HotPotQA/14 | `YES_NO` | failed by all 3 samples | yes | Marsilea |
| HotPotQA/15 | `ONE_OF[Bordan Tkachuk's former employer | Bordan Tkachuk's current employer]` | failed by all 3 samples | yes | Viglen |
| HotPotQA/16 | `YEAR` | failed by all 3 samples | yes | California Polytechnic State University |
| HotPotQA/17 | `YEAR` | failed by all 3 samples | yes | Commander James Bond RN |
| HotPotQA/19 | `ONE_OF[Ubisoft | Sierra Entertainment]` | failed by all 3 samples | yes | Rockstar San Diego |
| HotPotQA/20 | `YEAR` | failed by all 3 samples | yes | Ernst Willi Messerschmid |
| HotPotQA/25 | `CAPITALISED` | failed by all 3 samples | no | schoolmaster at J. L. Young's Adelaide Educational Institution and at Saint Peter's College. |
| HotPotQA/26 | `ONE_OF[USC Stadium | Los Angeles Memorial Coliseum]` | failed by all 3 samples | yes | StubHub Center |
| HotPotQA/27 | `ONE_OF[Queen Elizabeth II | Prince William]` | failed by all 3 samples | yes | Mayor of the City of New York |
| HotPotQA/29 | `NUMBER` | failed by all 3 samples | yes | most total touchdowns in NCAA history |
