"""DOGE: a neutral, sourced record of the 18th Lok Sabha (see GLOSSARY.md and docs/adr/)."""

from datetime import date

# v1 covers the 18th Lok Sabha only (ADR 0001).
LOK_SABHA = 18

# The 18th Lok Sabha's first Sitting, by its official calendar. Offices held from then on
# are the ones that matter.
FIRST_SITTING = date(2024, 6, 24)

# The 18th Lok Sabha's Constituencies, fixed by delimitation for the whole term.
CONSTITUENCIES = 543
