"""The three LLM calls all methods are built from (prompts in prompts.py)."""
import re

from . import prompts as P
from .humaneval import extract_code, solution_only


def generate_initial(llm, problem, temperature=0.0):
    """First solution from the docstring."""
    reply = llm.chat([
        {"role": "system", "content": P.SIMPLE_SYSTEM},
        {"role": "user", "content": P.simple_user(problem["prompt"])},
    ], temperature=temperature)
    return extract_code(reply, problem)


def self_reflect(llm, problem, code, feedback, analysis=""):
    """A few sentences on why the program fails its tests (analysis: improvement 1)."""
    return llm.chat([
        {"role": "system", "content": P.REFLECT_SYSTEM},
        {"role": "user", "content": P.reflect_user(problem["prompt"], solution_only(code, problem), feedback, analysis)},
    ], temperature=0.0, max_tokens=256).strip()


def improve(llm, problem, code, feedback, reflection, memory="", temperature=0.0):
    """A new program from the old one, its test feedback and the reflection."""
    reply = llm.chat([
        {"role": "system", "content": P.REFLEXION_SYSTEM},
        {"role": "user", "content": P.reflexion_user(
            problem["prompt"], solution_only(code, problem), feedback, reflection, memory)},
    ], temperature=temperature)
    return extract_code(reply, problem)


def normalise(code):
    """Whitespace-insensitive key for spotting duplicate programs."""
    return re.sub(r"\s+", "", code)
