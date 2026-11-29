"""Naive baselines that every component score is compared against (component-eval skill)."""

from __future__ import annotations

import re

from tutor_coach.taxonomy import GRADED_ERRORS

# Keyword classifier for the tutor's "why" answer — the floor the reasoning parser must clearly beat.
KEYWORDS = {
    "guess": r"guess|random|no idea|doesn'?t understand|don'?t understand|not understand|clicked|confus|"
             r"no method|without (a )?method|shot in the dark|picked",
    "misinterpret": r"misread|read the (question|problem)|different question|what (the question|it) (was )?ask|"
                    r"thought the question|mixed up what|understood the question|asked for",
    "careless": r"careless|slip|typo|rush|too fast|quick|attention|copied|by accident|mistyp|mental math",
    "right-idea": r"right track|on track|right path|partway|almost|close|mostly|missing (one|a) (piece|step|part)|"
                  r"didn'?t finish|not finish|nudge|incomplete",
}


def keyword_predict(text: str) -> str | None:
    """Most keyword hits wins (ties: taxonomy order); None when no keyword matches."""
    scores = {k: len(re.findall(p, text, re.IGNORECASE)) for k, p in KEYWORDS.items()}
    best = max(scores.values())
    return None if best == 0 else max(scores, key=lambda k: (scores[k], -GRADED_ERRORS.index(k)))
