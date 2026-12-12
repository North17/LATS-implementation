"""Prompts adapted from the LATS paper, Appendix F (programming)."""

# Initial solution (base LM / root node)
SIMPLE_SYSTEM = (
    "You are an AI that only responds with Python code, NOT ENGLISH. "
    "You will be given a function signature and its docstring by the user. "
    "Write your full implementation (restate the function signature) "
    "inside a single ```python code block. Include any needed imports."
)

def simple_user(prompt):
    return prompt


# Improved solution given feedback + reflection (Appendix F.2)
REFLEXION_SYSTEM = (
    "You are an AI Python assistant. You will be given your previous implementation of a "
    "function, a series of unit tests results, and your self-reflection on your previous "
    "implementation. Write your full implementation (restate the function signature) "
    "inside a single ```python code block. Only respond with code."
)

REFLEXION_FEWSHOT = '''Example 1:
[previous impl]:
```python
def add(a: int, b: int) -> int:
    """Given integers a and b, return the total value of a and b."""
    return a - b
```

[unit test results from previous impl]:
Tested passed:

Tests failed:
assert add(1, 2) == 3  # output: -1
assert add(1, 2) == 4  # output: -1

[reflection on previous impl]:
The implementation failed the test cases where the input integers are 1 and 2. The issue arises because the code does not add the two integers together, but instead subtracts the second integer from the first. To fix this issue, we should change the operator from `-` to `+` in the return statement.

[improved impl]:
```python
def add(a: int, b: int) -> int:
    """Given integers a and b, return the total value of a and b."""
    return a + b
```
'''

def reflexion_user(problem_prompt, prev_impl, feedback, reflection, memory=""):
    mem = f"\n[reflections from earlier failed attempts]:\n{memory}\n" if memory else ""
    return (f"{REFLEXION_FEWSHOT}\n\n[function to implement]:\n```python\n{problem_prompt}\n```\n"
            f"{mem}\n[previous impl]:\n```python\n{prev_impl}\n```\n\n"
            f"[unit test results from previous impl]:\n{feedback}\n\n"
            f"[reflection on previous impl]:\n{reflection}\n\n[improved impl]:")


# Self-reflection (Appendix F.3)
REFLECT_SYSTEM = (
    "You are a Python programming assistant. You will be given a function implementation and "
    "a series of unit test results. Your goal is to write a few sentences to explain why your "
    "implementation is wrong, as indicated by the tests. You will need this as guidance when "
    "you try again later. Only provide the few sentence description in your answer, not the "
    "implementation. Note: the tests themselves may occasionally be wrong; if a failing test "
    "contradicts the docstring, say so."
)

def reflect_user(problem_prompt, impl, feedback, analysis=""):
    """analysis: the [error analysis] block from diagnose.py (improvement 1), or empty."""
    extra = f"{analysis}\n\n" if analysis else ""
    return (f"[function to implement]:\n```python\n{problem_prompt}\n```\n\n"
            f"[implementation]:\n```python\n{impl}\n```\n\n"
            f"[unit test results]:\n{feedback}\n\n{extra}[self-reflection]:")


# Internal test generation (Appendix F.4)
TESTGEN_SYSTEM = (
    "You are an AI coding assistant that can write unique, diverse, and intuitive unit tests "
    "for functions given the signature and docstring. Respond ONLY with Python assert "
    "statements, one per line, of the form `assert func(args) == expected`. No comments, "
    "no explanations."
)

TESTGEN_FEWSHOT = '''[function signature]:
def add3Numbers(x, y, z):
    """ Add three numbers together.
    This function takes three numbers as input and returns the sum of the three numbers.
    """

[unit tests]:
assert add3Numbers(1, 2, 3) == 6
assert add3Numbers(-1, 2, 3) == 4
assert add3Numbers(1, -2, 3) == 2
assert add3Numbers(1, 2, -3) == 0
assert add3Numbers(-3, -2, -1) == -6
assert add3Numbers(0, 0, 0) == 0
'''

def testgen_user(problem_prompt, n_tests):
    return (f"{TESTGEN_FEWSHOT}\n[function signature]:\n{problem_prompt}\n\n"
            f"Write {n_tests} unit tests.\n[unit tests]:")
