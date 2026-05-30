import re
from typing import Optional, Tuple, Dict, List

# Default patterns for common numbering styles
DEFAULT_PATTERNS = {
    1: [
        r'^I\.?\s+',          # I.  or I
        r'^II\.?\s+',         # II.
        r'^III\.?\s+',        # III.
        r'^IV\.?\s+',         # IV.
        r'^V\.?\s+',          # V.
        r'^[1-9]\.\s+',       # 1. 2. 3. …
        r'^[A-Z]\.\s+',       # A. B. C. …
    ],
    2: [
        r'^I\.\d+\.?\s+',     # I.1. I.2.
        r'^[1-9]\.[1-9]\.?\s+', # 1.1. 1.2.
        r'^[A-Z]\.\d+\.?\s+',   # A.1. A.2.
    ],
    3: [
        r'^I\.\d+\.\d+\.?\s+',  # I.1.1.
        r'^[1-9]\.[1-9]\.[1-9]\.?\s+', # 1.1.1.
        r'^[A-Z]\.\d+\.\d+\.?\s+',     # A.1.1.
    ],
}

def detect_heading_level(
    text: str,
    custom_patterns: Optional[Dict[int, List[str]]] = None
) -> Tuple[Optional[int], float]:
    """
    Return (level, confidence) if text matches a heading pattern.
    Level is 1,2,3; confidence 0-100. Returns (None, 0) if no match.
    """
    if not text or len(text) > 200:  # headings are usually short
        return None, 0

    patterns = custom_patterns or DEFAULT_PATTERNS

    best_level = None
    best_confidence = 0.0

    for level, pattern_list in patterns.items():
        for pat in pattern_list:
            if re.match(pat, text, re.IGNORECASE):
                # Confidence: longer match = higher confidence
                match_len = len(re.match(pat, text, re.IGNORECASE).group(0))
                confidence = min(100, 70 + match_len)  # base 70 + length bonus
                if confidence > best_confidence:
                    best_level = level
                    best_confidence = confidence
                break  # first match for this level

    return best_level, best_confidence

