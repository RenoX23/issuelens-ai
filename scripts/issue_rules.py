"""Keyword classification shared by the experiment and the demo."""

import re
from typing import Literal

Label = Literal["bug", "feature", "question"]


def rule_label(text: str) -> Label:
    """Apply the fixed benchmark rule set."""
    text = text.casefold()
    if re.search(r"\b(bug|error|exception|crash|fail(?:ed|ure|ing)?)\b", text):
        return "bug"
    if re.search(r"\b(feature|enhancement|request|proposal)\b", text):
        return "feature"
    return "question"
