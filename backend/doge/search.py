"""Finding a seat by its Member's name or its Constituency's name.

Each word of the query must begin a word of the Member's name or the Constituency's
name, so partial names match, and initials and titles are optional: "Purandeswari",
"D Purandeswari", "Dr. D. Purandeswari" and "purande" all find "D. Purandeswari".
When nothing matches that way, near spellings are offered instead ("Purandeshwari").
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

# Titles sansad.in writes before names. A query may leave them out or add them.
TITLES = frozenset(
    {"shri", "sri", "smt", "shrimati", "dr", "prof", "adv", "ms", "mr", "mrs", "km", "kumari", "thiru", "com"}
)

# How alike two words must be to count as a near spelling (difflib's ratio).
NEAR = 0.8


@dataclass(frozen=True)
class Searchable[T]:
    """A seat to search: its Constituency, and its Member's name unless it is vacant."""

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
    """Seats whose Constituency matches come first, in state order; then seats whose
    Member's name matches, whole words before partial ones ("Singh" before
    "Singhal"), by name."""
    terms = _terms(query)
    if not terms:
        return Found([], near_spellings=False)
    seats = [(seat, _words(seat.constituency), _words(seat.member or "")) for seat in candidates]

    def order(found: tuple[Searchable[T], set[str], set[str]]) -> tuple[bool, bool, str, str]:
        seat, place, name = found
        by_place = all(any(w.startswith(t) for w in place) for t in terms)
        whole = all(t in place | name for t in terms)
        return (not by_place, not whole, *((seat.constituency, seat.state) if by_place else (seat.member or "", "")))

    exact = [found for found in seats if all(any(w.startswith(t) for w in found[1] | found[2]) for t in terms)]
    if exact:
        return Found([seat.item for seat, _, _ in sorted(exact, key=order)], near_spellings=False)
    near = [found for found in seats if all(any(_near(t, w) for w in found[1] | found[2]) for t in terms)]
    return Found([seat.item for seat, _, _ in sorted(near, key=order)], near_spellings=bool(near))


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def _words(text: str) -> set[str]:
    """The words of a name. Dotted initials also count joined up: "T.M." gives t, m and tm."""
    words: set[str] = set()
    for chunk in _fold(text).split():
        parts = re.findall(r"[a-z0-9]+", chunk)
        words.update(parts)
        if len(parts) > 1:
            words.add("".join(parts))
    return words


def _terms(query: str) -> Sequence[str]:
    terms = re.findall(r"[a-z0-9]+", _fold(query))
    without_titles = [term for term in terms if term not in TITLES]
    return without_titles or terms


def _near(term: str, word: str) -> bool:
    if word.startswith(term):
        return True
    if len(term) < 4:
        return False
    return max(SequenceMatcher(None, term, word).ratio(), SequenceMatcher(None, term, word[: len(term)]).ratio()) >= NEAR
