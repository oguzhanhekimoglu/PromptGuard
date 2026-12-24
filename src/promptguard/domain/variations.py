"""Rewrite inputs the way real users type them, to test how robust a prompt is (FR-53).

Every rewrite is deterministic, so runs stay comparable, and leaves the meaning of the text alone.
"""

import re
import unicodedata
from collections.abc import Callable
from typing import Literal, get_args

Variation = Literal["ascii", "typos", "no_punctuation"]
VARIATIONS: tuple[Variation, ...] = get_args(Variation)

# Letters without a Unicode decomposition into a base letter and an accent.
_PLAIN = str.maketrans({"ı": "i", "ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D"})
_LONG_WORD = re.compile(r"[^\W\d_]{5,}")
_PUNCTUATION = re.compile(r"[!?;…\"“”„«»()]|[.,:](?!\w)")
_EVERY = 3


def vary(text: str, variation: Variation) -> str:
    """Return ``text`` rewritten by ``variation``; may be unchanged if there is nothing to do."""
    return _REWRITES[variation](text)


def _ascii(text: str) -> str:
    """``şifremi`` -> ``sifremi``; letters of other scripts stay as they are."""
    return "".join(_base_letter(c) for c in text.translate(_PLAIN))


def _base_letter(char: str) -> str:
    base = unicodedata.normalize("NFD", char)[0]
    return base if char.isalpha() and base.isascii() else char


def _typos(text: str) -> str:
    """Swap two neighbouring letters in every third long word, starting with the first."""
    count = 0

    def swap(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return _swap_middle(match[0]) if count % _EVERY == 1 else match[0]

    return _LONG_WORD.sub(swap, text)


def _swap_middle(word: str) -> str:
    """Swap the first differing pair from the middle on; the first letter always stays."""
    for i in range(len(word) // 2, len(word) - 1):
        if word[i] != word[i + 1]:
            return word[:i] + word[i + 1] + word[i] + word[i + 2 :]
    return word


def _no_punctuation(text: str) -> str:
    """Drop sentence punctuation, but keep ``12,50``, ``10:30``, ``a.b@c.d`` and apostrophes."""
    return " ".join(_PUNCTUATION.sub(" ", text).split())


_REWRITES: dict[Variation, Callable[[str], str]] = {
    "ascii": _ascii,
    "typos": _typos,
    "no_punctuation": _no_punctuation,
}
