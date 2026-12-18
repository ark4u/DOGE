"""Finding a Constituency by its name or by its sitting Member's name.

Each word of the query must begin a word of the Member's name or the Constituency's
name, so partial names match, and initials and titles are optional: "Purandeswari",
"D Purandeswari", "Dr. D. Purandeswari" and "purande" all find "D. Purandeswari".
When nothing matches that way, near spellings are offered instead ("Purandeshwari").
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

from doge.slugs import ascii_fold

# Titles sansad.in writes before names. A query may leave them out or add them.
TITLES = frozenset(
    {"shri", "sri", "smt", "shrimati", "dr", "prof", "adv", "ms", "mr", "mrs", "km", "kumari", "thiru", "com"}
)

# How alike two words must be to count as a near spelling (difflib's ratio).
NEAR = 0.8


@dataclass(frozen=True)
class Searchable[T]:
    """A Constituency to search, with its sitting Member's name unless it is vacant."""

    item: T
    constituency: str
    state: str
    member: str | None


@dataclass(frozen=True)
class Found[T]:
    items: list[T]
    # True when nothing matched as written, and these are near spellings.
    near_spellings: bool


def search[T](query: str, candidates: Iterable[Searchable[T]]) -> Found[T]:
    """Constituencies whose name matches come first, in state order; then those whose
    Member's name matches, whole words before partial ones ("Singh" before
    "Singhal"), by name."""
    terms = _terms(query)
    if not terms:
        return Found([], near_spellings=False)
    indexed = [(c, _words(c.constituency), _words(c.member or "")) for c in candidates]

    def order(found: tuple[Searchable[T], set[str], set[str]]) -> tuple[bool, bool, str, str]:
        c, place, name = found
        by_place = all(any(w.startswith(t) for w in place) for t in terms)
        whole = all(t in place | name for t in terms)
        return (not by_place, not whole, *((c.constituency, c.state) if by_place else (c.member or "", "")))

    prefix_matches = [f for f in indexed if all(any(w.startswith(t) for w in f[1] | f[2]) for t in terms)]
    if prefix_matches:
        return Found([c.item for c, _, _ in sorted(prefix_matches, key=order)], near_spellings=False)
    near_matches = [f for f in indexed if all(any(_near(t, w) for w in f[1] | f[2]) for t in terms)]
    return Found([c.item for c, _, _ in sorted(near_matches, key=order)], near_spellings=bool(near_matches))


def _words(text: str) -> set[str]:
    """The words of a name. Dotted initials also count joined up: "T.M." gives t, m and tm."""
    words: set[str] = set()
    for chunk in ascii_fold(text).split():
        parts = re.findall(r"[a-z0-9]+", chunk)
        words.update(parts)
        if len(parts) > 1:
            words.add("".join(parts))
    return words


def _terms(query: str) -> Sequence[str]:
    terms = re.findall(r"[a-z0-9]+", ascii_fold(query))
    without_titles = [term for term in terms if term not in TITLES]
    return without_titles or terms


def _near(term: str, word: str) -> bool:
    if word.startswith(term):
        return True
    if len(term) < 4:
        return False
    return max(SequenceMatcher(None, term, word).ratio(), SequenceMatcher(None, term, word[: len(term)]).ratio()) >= NEAR
