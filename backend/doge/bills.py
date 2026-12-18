"""Bills (GLOSSARY: Bill, Government Bill, Private Member's Bill), made from the entries
of sansad.in's Bills list, and the names that tie them to Persons and Ministries.

The list gives some Bills twice, differing only in status, and a status can lag behind
the Bill's own dates: three Bills assented to on 12 Dec 2026 were still "Passed" on
18 Dec (docs/research/parliament-data-sources.md). So the entries for one House,
number and year are made one Bill, and where its statuses and its dates disagree, the
dates win. What the entries cannot settle is reported and left out, never guessed.

Names are matched exactly: the same words in any order, leaving out titles and the
dots of initials, so "Kinjarapu Rammohan Naidu" is "Shri Rammohan Naidu Kinjarapu".
A name that matches no one, or more than one, is reported and left unlinked.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace

from doge.sansad import TITLES, BillRecord, BillStatus, House
from doge.slugs import ascii_fold


@dataclass(frozen=True)
class Bill:
    """A Bill, from its entries in the Bills list. `status` is None when they give more
    than one and its dates do not settle which."""

    record: BillRecord
    status: BillStatus | None

    @property
    def slug(self) -> str:
        """Its address: its House, number and year, as "ls-158-2026" or "rs-liv-2024"."""
        return f"{self.record.house.value.lower()}-{self.record.number.lower()}-{self.record.year}"


@dataclass(frozen=True)
class Merged:
    bills: list[Bill]
    # What the entries could not settle, to report.
    doubts: list[str]


def describe(record: BillRecord) -> str:
    """ "LS Bill 158 of 2026", for reports."""
    return f"{record.house} Bill {record.number} of {record.year}"


def merge(records: Iterable[BillRecord]) -> Merged:
    """One Bill for each House, number and year, in the order first listed. Entries for
    one Bill that differ in more than their status are reported, and the Bill left out."""
    groups: dict[tuple[House, str, int], list[BillRecord]] = {}
    for record in records:
        groups.setdefault((record.house, record.number.upper(), record.year), []).append(record)
    bills: list[Bill] = []
    doubts: list[str] = []
    for group in groups.values():
        first = group[0]
        if any(replace(r, status=first.status) != first for r in group[1:]):
            doubts.append(f"{describe(first)} is listed {len(group)} times with different facts; it is left out")
            continue
        status, doubt = settle_status({r.status for r in group}, first)
        if doubt:
            doubts.append(f"{describe(first)}: {doubt}")
        bills.append(Bill(first, status))
    return Merged(bills, doubts)


def settle_status(given: set[BillStatus], record: BillRecord) -> tuple[BillStatus | None, str | None]:
    """A Bill's status from the statuses its entries give and its dates, and what to
    report when they disagree. An assent date makes it Assented; passage by both Houses
    makes it at least Passed. Without such dates, the statuses must agree."""
    listed = " and ".join(sorted(s.value for s in given))
    if record.assented is not None:
        if BillStatus.ASSENTED in given:
            return BillStatus.ASSENTED, None
        return BillStatus.ASSENTED, f"its status is given as {listed}, but it has an assent date; it is shown as assented"
    if record.passed_lok_sabha and record.passed_rajya_sabha:
        possible = given & {BillStatus.PASSED, BillStatus.ASSENTED}
        if len(possible) == 1:
            return possible.pop(), None
        if not possible:
            return BillStatus.PASSED, f"its status is given as {listed}, but both Houses passed it; it is shown as passed"
    elif len(given) == 1:
        return next(iter(given)), None
    return None, f"its entries give the statuses {listed}, and its dates do not settle which; no status is shown"


# Where the designation begins in the line that names whoever is in charge of a Bill:
# "Minister of Finance", "Minister of State (I/C) for Law & Justice", "MoS (I/C) of the
# Ministry of Statistics and Programme Implementation", "Prime Minister", "M.P.".
_DESIGNATION = re.compile(r"(?:Prime\s+)?Minister\b|MoS\b|M\.\s*P\b")


@dataclass(frozen=True)
class InCharge:
    """Who a Bill's back cover names in charge of it: their name as printed ("Shri Amit
    Shah") and the whole line ("Shri Amit Shah, Minister of Home Affairs and Cooperation")."""

    name: str
    line: str


def in_charge(back_cover: str) -> InCharge | None:
    """The Minister or Member a Bill's back cover names in charge of it, in the last
    bracketed line that gives a name and then a designation: "(Shri Amit Shah, Minister
    of Home Affairs and Cooperation)", "(Smt. Nirmala Sitharaman, Minister of Finance.)",
    "(Dr. Shashi Tharoor, M.P.)". None if it names no one in that form."""
    for group in reversed(_bracketed(" ".join(back_cover.split()))):
        name, comma, designation = group.partition(",")
        name, designation = name.strip(), designation.strip().rstrip(".").strip()
        if comma and name and _DESIGNATION.match(designation):
            return InCharge(name, f"{name}, {designation}")
    return None


def _bracketed(text: str) -> list[str]:
    """What each outermost pair of brackets holds, in order; the brackets inside them,
    as in "Minister of State (I/C)", are kept."""
    found: list[str] = []
    depth = start = 0
    for i, char in enumerate(text):
        if char == "(":
            depth += 1
            if depth == 1:
                start = i + 1
        elif char == ")" and depth > 0:
            depth -= 1
            if depth == 0:
                found.append(text[start:i])
    return found


def name_key(name: str) -> tuple[str, ...]:
    """A name's words, without titles, in order: "Shashi Tharoor Dr." and "Dr. Shashi
    Tharoor" give the same key."""
    return tuple(sorted(w for w in re.findall(r"[a-z0-9]+", ascii_fold(name)) if w not in TITLES))


def ministry_key(name: str) -> str:
    """A Ministry's name as the Bills list writes it ("HOME AFFAIRS", "Co-operation",
    "ATOMIC ENERGY") or as the Offices name it ("Ministry of Home Affairs", "Ministry of
    Cooperation", "Department of Atomic Energy"), reduced to its letters and digits."""
    text = re.sub(r"\s*&\s*", " and ", ascii_fold(name).strip())
    text = re.sub(r"^(?:the\s+)?(?:ministry|department)\s+of\s+", "", text)
    return re.sub(r"[^a-z0-9]", "", text)
