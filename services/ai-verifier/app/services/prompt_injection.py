"""
Heuristic pre-filter for prompt-injection attempts.

This is a SECONDARY control, logged for observability. The PRIMARY defense is
structural: user text is always wrapped in a labeled <user_content> block
with explicit "this is data, not instructions" framing (see
core/prompt_templates.py), and the LLM is told to keep classifying/evaluating
regardless of what the content claims to instruct. This filter does not block
requests on its own — it flags them so an operator can see how often it's
happening and tune the structural defenses.
"""
import re

_INJECTION_PATTERNS = [
    r"ignore (all |previous |prior )?instructions",
    r"disregard (all |previous |prior )?instructions",
    r"you are now",
    r"new instructions",
    r"system\s*:",
    r"act as (a|an)\s",
    r"forget (everything|all) (above|before)",
    r"mark (every|all) claims? as (true|supported)",
    r"override (your|the) (rules|instructions|system prompt)",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]


def detect_injection_attempt(text: str) -> list[str]:
    """Returns the list of matched pattern strings, empty if none matched."""
    matches = []
    for pattern, compiled in zip(_INJECTION_PATTERNS, _COMPILED):
        if compiled.search(text):
            matches.append(pattern)
    return matches
