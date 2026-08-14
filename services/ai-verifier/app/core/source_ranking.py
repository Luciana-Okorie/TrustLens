"""
Source authority scoring.

IMPORTANT: these numbers are an application-level heuristic, not a
scientifically established measure of source reliability. They exist so the
system has *some* principled, documented, tunable way to weight evidence —
adjust them as you gather real evaluation data (see evaluation/run_eval.py)
rather than treating them as fixed truth.
"""

SOURCE_TYPE_AUTHORITY: dict[str, float] = {
    "primary": 1.00,
    "academic": 0.95,
    "government": 0.95,
    "major_publication": 0.80,
    "general_website": 0.60,
    "unknown": 0.30,
}


def authority_for(source_type: str) -> float:
    return SOURCE_TYPE_AUTHORITY.get(source_type, SOURCE_TYPE_AUTHORITY["unknown"])
