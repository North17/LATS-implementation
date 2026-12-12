"""Few-shot plain-text prompts for HotPotQA (the LATS paper's ReAct setup)."""

# ReAct agent (the paper's Appendix, 2 examples)
REACT_HEAD = """Solve a question answering task with interleaving Thought, Action, Observation steps. Action can be three types:
(1) Search[entity]: returns the first sentences of the Wikipedia page, or similar entities if it does not exist.
(2) Lookup[keyword]: returns the next sentence containing the keyword in the current page.
(3) Finish[answer]: finishes the task. The answer must be short (an entity, a number, a date, or yes/no).

Question: Which magazine was started first, Arthur's Magazine or First for Women?
Thought 1: I need to search Arthur's Magazine and First for Women and compare the start years.
Action 1: Search[Arthur's Magazine]
Observation 1: Arthur's Magazine (1844-1846) was an American literary periodical published in Philadelphia.
Thought 2: Arthur's Magazine started in 1844. Now I need First for Women.
Action 2: Search[First for Women]
Observation 2: First for Women is a woman's magazine published by Bauer Media Group. It was started in 1989.
Thought 3: 1844 is earlier than 1989, so Arthur's Magazine was first.
Action 3: Finish[Arthur's Magazine]

Question: What is the elevation range for the area that the eastern sector of the Colorado orogeny extends into?
Thought 1: I need to find the area the eastern sector extends into, then its elevation range.
Action 1: Search[Colorado orogeny]
Observation 1: The Colorado orogeny was an episode of mountain building in Colorado and surrounding areas.
Thought 2: It does not mention the eastern sector, so I will look it up.
Action 2: Lookup[eastern sector]
Observation 2: (Result 1 / 1) The eastern sector extends into the High Plains.
Thought 3: I need the elevation range of the High Plains.
Action 3: Search[High Plains (United States)]
Observation 3: The High Plains rise in elevation from around 1,800 to 7,000 ft.
Thought 4: The elevation range is 1,800 to 7,000 ft.
Action 4: Finish[1,800 to 7,000 ft]

"""

# Closed-book chain of thought (consensus rule of the check filter)
COT = """Answer the question by reasoning briefly, then give the final answer as Finish[answer]. The answer must be short (an entity, a number, a date, or yes/no).

Question: Which magazine was started first, Arthur's Magazine or First for Women?
Thought: Arthur's Magazine was started in 1844 and First for Women in 1989, so Arthur's Magazine was first.
Finish[Arthur's Magazine]

Question: What is the elevation range for the area that the eastern sector of the Colorado orogeny extends into?
Thought: The eastern sector extends into the High Plains, which rise from around 1,800 to 7,000 ft.
Finish[1,800 to 7,000 ft]

Question: {q}
Thought:"""

# Value function: the LM judges the latest step; we read P(good) + 0.5 * P(maybe)
VALUE_INTRO = ("Judge the latest step of a question answering agent that uses Wikipedia (Search, Lookup, Finish). "
               "Answer good (correct and making progress), maybe, or bad (failed search, wrong direction, or unsupported answer).\n\n")
_Q1 = "Which magazine was started first, Arthur's Magazine or First for Women?"
VALUE_EXAMPLES = [
    (_Q1, "Action 1: Search[Arthur's Magazine]\nObservation 1: Arthur's Magazine (1844-1846) was an American literary periodical published in Philadelphia.", "good"),
    (_Q1, "Action 1: Search[First for Women magazine founding year and founder birthday]\nObservation 1: Could not find [First for Women magazine founding year and founder birthday]. Similar: ['First for Women', 'Women']", "bad"),
    (_Q1, "Action 1: Search[Arthur's Magazine]\nObservation 1: Arthur's Magazine (1844-1846) was an American literary periodical.\nAction 2: Search[First for Women]\nObservation 2: First for Women is a woman's magazine. It was started in 1989.\nAction 3: Finish[Arthur's Magazine]\nObservation 3: Episode finished.", "good"),
    (_Q1, "Action 1: Finish[First for Women]\nObservation 1: Episode finished.", "bad"),
    ("What is the elevation range for the area that the eastern sector of the Colorado orogeny extends into?", "Action 1: Search[Colorado orogeny]\nObservation 1: The Colorado orogeny was an episode of mountain building in Colorado and surrounding areas.", "maybe"),
]

VALUE_SHOTS = VALUE_INTRO + "".join(f"Question: {q}\n{t}\nVerdict: {v}\n\n" for q, t, v in VALUE_EXAMPLES)

# Self-reflection after a failed trajectory
REFL_HEAD = ("A question answering agent using Wikipedia (Search, Lookup, Finish) failed. "
             "Write ONE short sentence of advice for the next attempt. Do not guess the answer.\n")

# Model-written answer checks
CHECK_PROMPT = """Write checks that the correct answer to a question must pass. Use only these forms, one per line:
YES_NO            the answer is yes or no
NUMBER            the answer contains a number
YEAR              the answer contains a year
DATE              the answer is a date
ONE_OF[a | b]     the answer is one of the listed options
CONTAINS[word]    the answer contains this word
NOT[text]         the answer is not this text
MAX_WORDS[n]      the answer has at most n words
CAPITALISED       the answer is a proper name

Question: Which magazine was started first, Arthur's Magazine or First for Women?
Checks:
ONE_OF[Arthur's Magazine | First for Women]
CAPITALISED
MAX_WORDS[4]

Question: What is the elevation range for the area that the eastern sector of the Colorado orogeny extends into?
Checks:
NUMBER
CONTAINS[ft]
MAX_WORDS[6]

Question: Were Scott Derrickson and Ed Wood of the same nationality?
Checks:
YES_NO
MAX_WORDS[1]

Question: {q}
Checks:
"""
