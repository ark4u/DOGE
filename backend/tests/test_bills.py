"""Bills: those introduced in the 18th Lok Sabha and those from the Rajya Sabha it took up,
loaded from sansad.in's Bills lists of 18 Dec 2026 and the back covers of the Government
Bills' texts, and read on the Bill, Member, Person, Ministry, Session and Sitting pages."""

from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import date, datetime
from typing import Any

import pytest
from sqlalchemy import Engine, text

from doge.bills import Match, Names, settle_status
from doge.clock import IST
from doge.loader import load_bills, load_sessions
from doge.sansad import BillKind, BillRecord, BillStatus, FetchFailed, House, SavedResponse, ShapeChanged
from tests.conftest import (
    BILLS_LS,
    FETCHED,
    MEMBERS,
    MEMBERS_AND_OFFICES,
    VACANT,
    Site,
    at,
    load_members_and_offices,
    saved,
    saved_bills,
    saved_offices,
    saved_sessions,
    start_from,
)

# When the saved Bills lists were fetched, as the tests stop the clock.
READ = at("2026-12-18 22:03")
LS = "Lok Sabha Secretariat"
RS = "Rajya Sabha Secretariat"
LS_BILLS_PAGE = "https://sansad.in/ls/legislation/bills"
RS_BILLS_PAGE = "https://sansad.in/rs/legislation/bills"
TEXTS = "https://sansad.in/getFile/BillsTexts/"
# The text of the Union Territories Laws (Amendment) Second Bill, 2026 as introduced,
# whose back cover names Amit Shah.
UNION_TERRITORIES_TEXT = TEXTS + "LSBillTexts/Asintroduced/AS%20UNION11302026124532PM.pdf?source=legislation"
THAROOR = "/members/4569-thiruvananthapuram-keralam"
KANIMOZHI = "/members/4960-thoothukkudi-tamil-nadu"


def source(url: str, credit: str = LS) -> dict[str, str]:
    return {"credit": credit, "url": url, "fetched_at": READ.now().isoformat()}


def stage(stage: str, house: str | None, date: str | None) -> dict[str, Any]:
    return {"stage": stage, "house": house, "date": date}


def with_bills(engine: Engine, *responses: SavedResponse) -> Site:
    """The saved Members and Offices loaded at FETCHED, then the saved Bills at READ.
    Responses given answer in front of the saved ones."""
    site = Site(engine, *responses, saved(MEMBERS), saved(VACANT), *saved_offices(), *saved_bills())
    if responses:
        load_members_and_offices(engine, site)
    else:
        start_from(engine, MEMBERS_AND_OFFICES, lambda: load_members_and_offices(engine, site))
    load_bills(engine, site.client(READ))
    return site


def slugs(bills: list[dict[str, Any]]) -> list[str]:
    return [b["slug"] for b in bills]


def test_a_bill_from_the_rajya_sabha_that_the_lok_sabha_took_up_has_dated_stages_in_both_houses(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        site = with_bills(engine)

    page = site.get("/bills/rs-liv-2024", READ)

    as_introduced = TEXTS + "RSBillTexts/Asintroduced/Boilers%20bill-E88202482635PM.pdf?source=legislation"
    assert page == {
        "slug": "rs-liv-2024",
        "house": "RS",
        "number": "LIV",
        "year": 2024,
        "title": "The Boilers Bill, 2024",
        "kind": "government",
        # The list gives it twice, Assented and Passed; it has an assent date.
        "status": "assented",
        "introduced_date": "2024-08-08",
        "category": "Ordinary Bill",
        "ministry": {"slug": "commerce-and-industry", "name": "Ministry of Commerce and Industry"},
        "ministry_as_given": "COMMERCE AND INDUSTRY",
        # The Members loaded name him Piyush Vedprakash Goyal: no one has this whole name,
        # and he is the only one with its first and last names.
        "in_charge": {
            "as_given": "Shri Piyush Goyal, Minister of Commerce and Industry",
            "person": {"slug": "5551-piyush-vedprakash-goyal", "name": "Piyush Vedprakash Goyal"},
            "member_slug": None,
            "source": source(as_introduced, RS),
        },
        "stages": [
            stage("introduced", "RS", "2024-08-08"),
            stage("passed", "RS", "2024-12-04"),
            stage("passed", "LS", "2025-03-25"),
            stage("assented", None, "2025-04-04"),
        ],
        "act": {"number": "12", "year": 2025},
        "documents": [
            {"kind": "as_introduced", "url": as_introduced},
            {
                "kind": "as_passed_by_rajya_sabha",
                "url": TEXTS + "RSBillTexts/PassedRajyaSabha/As%20Passed%20RS%20Boilers-E1252024125816PM.pdf"
                "?source=legislation",
            },
            {
                "kind": "as_passed_by_both_houses",
                "url": TEXTS + "RSBillTexts/PassedBothHouses/THE%20BOILERS%20BILL,%202025411202520843PM.pdf"
                "?source=legislation",
            },
            {"kind": "errata", "url": TEXTS + "RSBillTexts/Errata/Boilers-E88202495828PM.pdf?source=legislation"},
        ],
        "source": source(RS_BILLS_PAGE, RS),
    }
    assert (
        "'Shri Piyush Goyal', in charge of LS Bill 104 of 2026, LS Bill 108 of 2025, RS Bill LIV of 2024, "
        "matches no one by the whole name; it is linked to Piyush Vedprakash Goyal, the only one loaded with "
        "the same first and last names"
    ) in caplog.messages
    assert slugs(site.get("/people/5551-piyush-vedprakash-goyal", READ)["bills_in_charge"]) == [
        "ls-104-2026",
        "ls-108-2025",
        "rs-liv-2024",
    ]


def test_lists_each_bill_introduced_in_or_taken_up_by_the_18th_lok_sabha_once(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        site = with_bills(engine)

    bills = site.get("/bills", READ)

    # 294 entries in the Lok Sabha's list give 279 Bills: 15 are listed twice, once with
    # the status Assented and once Passed. Each Rajya Sabha list gives 11 entries for 6 Bills.
    assert Counter((b["house"], b["kind"]) for b in bills["bills"]) == {
        ("LS", "private_member"): 202,
        ("LS", "government"): 77,
        ("RS", "government"): 6,
    }
    assert len(set(slugs(bills["bills"]))) == 285
    assert [b["slug"] for b in bills["bills"] if b["house"] == "RS"] == [
        "rs-lxxii-2026",
        "rs-lix-2026",
        "rs-xli-2026",
        "rs-ix-2025",
        "rs-liv-2024",
        "rs-lii-2024",
    ]
    dates = [b["introduced_date"] for b in bills["bills"]]
    assert dates == sorted(dates, reverse=True)
    assert bills["sources"] == [source(LS_BILLS_PAGE), source(RS_BILLS_PAGE, RS)]
    # Listed as Assented and as Passed, with an assent date: one Bill, Assented.
    assert next(b for b in bills["bills"] if b["slug"] == "ls-154-2026")["status"] == "assented"
    # Listed only as Passed, with an assent date four days before the list was fetched.
    assert next(b for b in bills["bills"] if b["slug"] == "ls-158-2026")["status"] == "assented"
    assert (
        "LS Bill 158 of 2026: its status is given as passed, but it has an assent date; it is shown as assented"
    ) in caplog.messages


def test_a_private_members_bill_links_its_member_whose_page_lists_their_bills(engine: Engine) -> None:
    site = with_bills(engine)

    page = site.get("/bills/ls-10-2025", READ)

    assert {k: page[k] for k in ("title", "kind", "status", "in_charge", "stages", "act")} == {
        "title": "The Occupational Safety, Health and Working Conditions Code (Amendment) Bill, 2025 "
        "(Amendment of section 2, etc.).",
        "kind": "private_member",
        "status": "pending",
        "in_charge": {
            "as_given": "Shashi Tharoor Dr.",
            "person": {"slug": "4569-shashi-tharoor", "name": "Shashi Tharoor"},
            "member_slug": "4569-thiruvananthapuram-keralam",
            "source": source(LS_BILLS_PAGE),
        },
        # Introduced, and not yet passed by either House.
        "stages": [
            stage("introduced", "LS", "2025-12-05"),
            stage("passed", "LS", None),
            stage("passed", "RS", None),
            stage("assented", None, None),
        ],
        "act": None,
    }
    member = site.get(THAROOR, READ)
    assert slugs(member["private_members_bills"]) == [
        "ls-10-2025",
        "ls-128-2024",
        "ls-263-2024",
        "ls-26-2024",
        "ls-27-2024",
        "ls-61-2024",
    ]
    assert member["bills_sources"] == [source(LS_BILLS_PAGE)]
    # A Member's Private Member's Bills are on their Member page; their Person page lists
    # the Government Bills in their charge, of which he has none.
    assert site.get("/people/4569-shashi-tharoor", READ)["bills_in_charge"] == []


def test_an_introducing_member_whose_whole_name_matches_no_member_is_linked_by_first_and_last_names_and_reported(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        site = with_bills(engine)

    page = site.get("/bills/ls-30-2025", READ)

    # The Member list names her Kanimozhi Rajathi Karunanidhi.
    assert page["in_charge"] == {
        "as_given": "Kanimozhi Karunanidhi Smt.",
        "person": {"slug": "4960-kanimozhi-rajathi-karunanidhi", "name": "Kanimozhi Rajathi Karunanidhi"},
        "member_slug": "4960-thoothukkudi-tamil-nadu",
        "source": source(LS_BILLS_PAGE),
    }
    assert slugs(site.get(KANIMOZHI, READ)["private_members_bills"]) == ["ls-30-2025", "ls-52-2025", "ls-92-2025"]
    # Every name linked by first and last names alone is reported: hers and Piyush
    # Goyal's, and no others.
    assert [m for m in caplog.messages if "first and last names" in m] == [
        "'Kanimozhi Karunanidhi Smt.', in charge of LS Bill 30 of 2025, LS Bill 52 of 2025, LS Bill 92 of 2025, "
        "matches no one by the whole name; it is linked to Kanimozhi Rajathi Karunanidhi, the only one loaded "
        "with the same first and last names",
        "'Shri Piyush Goyal', in charge of LS Bill 104 of 2026, LS Bill 108 of 2025, RS Bill LIV of 2024, "
        "matches no one by the whole name; it is linked to Piyush Vedprakash Goyal, the only one loaded with "
        "the same first and last names",
    ]
    # No other name in the Bills is left unlinked.
    assert [m for m in caplog.messages if m.startswith("'") and "left unlinked" in m] == []


@pytest.mark.parametrize(
    ("name", "matched"),
    [
        # The same words in any order, without titles, dots or doubled spaces.
        ("Asha Devi Example", Match([1])),
        ("Smt.  Example, Asha Devi", Match([1])),
        # No one has the whole name; one has its first and last names.
        ("Shri Ravi Sample", Match([3], loosely=True)),
        # No one has the whole name, and two have its first and last names: unlinked.
        ("Dr. Asha Example", Match([1, 2], loosely=True)),
        # No one has the whole name or its first and last names: unlinked.
        ("Mohan Sample", Match([], loosely=True)),
        # Two have the whole name: unlinked, and their first and last names are not tried.
        ("Kiran Patil Example", Match([4, 5])),
    ],
)
def test_a_name_is_matched_whole_and_then_by_first_and_last_names(name: str, matched: Match) -> None:
    # Made-up names, not anyone's.
    names = Names(
        [
            (1, "Asha Devi Example"),
            (2, "Asha Rani Example"),
            (3, "Ravi Kumar Sample"),
            (4, "Kiran Patil Example"),
            (5, "Example Kiran Patil"),
        ]
    )

    assert names.match(name) == matched


def test_an_old_ministry_name_is_shown_as_the_list_gives_it_unlinked_and_reported(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        site = with_bills(engine)

    page = site.get("/bills/ls-112-2024", READ)

    # The Ministry of Shipping is now the Ministry of Ports, Shipping and Waterways; no
    # name is mapped to another.
    assert (page["ministry"], page["ministry_as_given"]) == (None, "SHIPPING")
    assert [m for m in caplog.messages if m.startswith("Ministry ")] == [
        "Ministry 'ENVIRONMENT AND FORESTS', of LS Bill 79 of 2024, LS Bill 81 of 2024, LS Bill 46 of 2024, "
        "LS Bill 60 of 2024, matches no Ministry loaded; it is left unlinked",
        "Ministry 'LABOUR', of LS Bill 79 of 2025, LS Bill 83 of 2025, LS Bill 56 of 2024, matches no Ministry "
        "loaded; it is left unlinked",
        "Ministry 'SHIPPING', of LS Bill 111 of 2024, LS Bill 112 of 2024, matches no Ministry loaded; it is "
        "left unlinked",
        "Ministry 'WATER RESOURCES', of LS Bill 85 of 2024, LS Bill 29 of 2024, LS Bill 47 of 2024, matches no "
        "Ministry loaded; it is left unlinked",
    ]


def test_a_government_bills_minister_comes_from_its_text_and_lists_it_with_their_ministry(engine: Engine) -> None:
    site = with_bills(engine)

    page = site.get("/bills/ls-160-2026", READ)

    assert page["in_charge"] == {
        "as_given": "Shri Amit Shah, Minister of Home Affairs and Cooperation",
        "person": {"slug": "5021-amit-shah", "name": "Amit Shah"},
        "member_slug": None,
        "source": source(UNION_TERRITORIES_TEXT),
    }
    assert page["ministry"] == {"slug": "home-affairs", "name": "Ministry of Home Affairs"}
    assert page["stages"] == [
        stage("introduced", "LS", "2026-11-30"),
        stage("passed", "LS", "2026-12-01"),
        stage("passed", "RS", "2026-12-03"),
        stage("assented", None, "2026-12-12"),
    ]
    person = site.get("/people/5021-amit-shah", READ)
    assert "ls-160-2026" in slugs(person["bills_in_charge"])
    # Two of his Bills began in the Rajya Sabha, so both Houses' Bills lists are credited.
    assert {b["house"] for b in person["bills_in_charge"]} == {"LS", "RS"}
    assert person["bills_sources"] == [source(LS_BILLS_PAGE), source(RS_BILLS_PAGE, RS)]
    assert site.get("/members/5021-gandhinagar-gujarat", READ)["private_members_bills"] == []
    ministry = site.get("/ministries/home-affairs", READ)
    assert "ls-160-2026" in slugs(ministry["bills"])
    # Kanimozhi Karunanidhi's Private Member's Bill is listed under Home Affairs too, but
    # the Ministry page lists only Government Bills.
    assert "ls-30-2025" not in slugs(ministry["bills"])
    assert ministry["bills_sources"] == [source(LS_BILLS_PAGE), source(RS_BILLS_PAGE, RS)]
    # A Minister of State with independent charge, as the back cover writes it.
    assert site.get("/bills/ls-158-2026", READ)["in_charge"]["as_given"] == (
        "Shri Arjun Ram Meghwal, Minister of State (I/C) for Law & Justice and Minister of State of "
        "Parliamentary Affairs"
    )
    assert slugs(site.get("/people/4399-arjun-ram-meghwal", READ)["bills_in_charge"])[:1] == ["ls-158-2026"]


def test_a_scanned_text_names_no_minister_and_is_reported(engine: Engine, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="doge.loader"):
        site = with_bills(engine)

    assert site.get("/bills/ls-75-2024", READ)["in_charge"] is None
    scanned = TEXTS + "LSBillTexts/Asintroduced/bill%20no-75%20EV85202462524PM.pdf?source=legislation"
    assert (
        "LS Bill 75 of 2024: the back cover of its text names no Minister in charge "
        f"(it has no text to read, as a scan has not); {scanned}"
    ) in caplog.messages
    # Every other Government Bill's back cover names its Minister.
    with site.engine.connect() as connection:
        unnamed = connection.execute(
            text("SELECT slug FROM bill WHERE kind = 'government' AND in_charge IS NULL ORDER BY slug")
        ).scalars()
        assert list(unnamed) == ["ls-15-2025", "ls-34-2025", "ls-35-2025", "ls-37-2025", "ls-38-2025", "ls-75-2024"]


def test_the_session_page_counts_the_bills_passed_and_a_sitting_lists_the_lok_sabhas_stages(engine: Engine) -> None:
    site = Site(engine, *saved_sessions(), *saved_bills())
    load_sessions(engine, site.client(at("2026-12-18 09:00")))
    load_bills(engine, site.client(READ))

    session = site.get("/sessions/8", READ)

    # Passed by the Lok Sabha during Session 8, in the order it passed them; two of them
    # came from the Rajya Sabha.
    assert slugs(session["bills_passed"]) == [
        "ls-139-2026",
        "rs-lix-2026",
        "ls-140-2026",
        "ls-128-2026",
        "ls-149-2026",
        "ls-147-2026",
        "ls-150-2026",
        "rs-lxxii-2026",
        "ls-153-2026",
        "ls-155-2026",
        "ls-156-2026",
        "ls-154-2026",
        "ls-158-2026",
        "ls-159-2026",
        "ls-160-2026",
    ]
    assert session["bills_sources"] == [source(LS_BILLS_PAGE), source(RS_BILLS_PAGE, RS)]
    sitting = site.get("/sittings/2026-12-01", READ)
    assert [(m["bill"]["slug"], m["stages"]) for m in sitting["bills"]] == [
        (slug, [stage("passed", "LS", "2026-12-01")]) for slug in ("ls-158-2026", "ls-159-2026", "ls-160-2026")
    ]
    assert sitting["bills_sources"] == [source(LS_BILLS_PAGE)]
    # On 30 Nov 2026 the three were introduced.
    assert [m["stages"] for m in site.get("/sittings/2026-11-30", READ)["bills"]] == [
        [stage("introduced", "LS", "2026-11-30")]
    ] * 3
    # On 30 Jul 2026 the Lok Sabha passed a Bill from the Rajya Sabha, and the Rajya Sabha
    # passed LS Bill 139 of 2026: only the Lok Sabha's stage is listed.
    sitting = site.get("/sittings/2026-07-30", READ)
    assert [(m["bill"]["slug"], m["stages"]) for m in sitting["bills"]] == [
        ("rs-lix-2026", [stage("passed", "LS", "2026-07-30")])
    ]
    assert sitting["bills_sources"] == [source(RS_BILLS_PAGE, RS)]
    # On 3 Dec 2026 only the Rajya Sabha passed Bills, and on 6 Aug 2026 LS Bill 150 of
    # 2026 passed the Lok Sabha the day two others were assented to.
    assert site.get("/sittings/2026-12-03", READ)["bills"] == []
    assert [(m["bill"]["slug"], m["stages"]) for m in site.get("/sittings/2026-08-06", READ)["bills"]] == [
        ("ls-150-2026", [stage("passed", "LS", "2026-08-06")])
    ]


def test_a_bills_list_that_changed_shape_fails_loudly_and_keeps_the_bills_loaded(engine: Engine) -> None:
    site = Site(engine, *saved_bills())
    load_bills(engine, site.client(READ))
    changed = saved(BILLS_LS)
    changed.body["records"][0]["billType"] = "Hybrid"
    later = Site(engine, changed, *saved_bills())

    with pytest.raises(ShapeChanged, match="Hybrid"):
        load_bills(engine, later.client(at("2026-12-19 09:00")))

    bills = site.get("/bills", READ)
    assert len(bills["bills"]) == 285
    assert bills["sources"] == [source(LS_BILLS_PAGE), source(RS_BILLS_PAGE, RS)]


def test_a_bills_text_is_read_once_and_one_that_cannot_be_fetched_is_reported_after_the_rest_load(
    engine: Engine,
) -> None:
    lists = [r for r in saved_bills() if "/getFile/" not in r.url]
    union_territories = next(r for r in saved_bills() if r.url == UNION_TERRITORIES_TEXT)
    without_one = Site(engine, *(r for r in saved_bills() if r.url != UNION_TERRITORIES_TEXT))

    with pytest.raises(ExceptionGroup) as failed:
        load_bills(engine, without_one.client(READ))

    assert [type(e) for e in failed.value.exceptions] == [FetchFailed]
    assert UNION_TERRITORIES_TEXT in str(failed.value.exceptions[0])
    assert len(without_one.get("/bills", READ)["bills"]) == 285
    assert without_one.get("/bills/ls-160-2026", READ)["in_charge"] is None
    # The next load reads only the text it could not fetch.
    load_bills(engine, Site(engine, *lists, union_territories).client(at("2026-12-19 09:00")))
    assert without_one.get("/bills/ls-160-2026", READ)["in_charge"]["as_given"] == (
        "Shri Amit Shah, Minister of Home Affairs and Cooperation"
    )
    # And then none: with no texts to fetch, the Bills load in full.
    assert load_bills(engine, Site(engine, *lists).client(at("2026-12-20 09:00"))) == 285


def pdf(*pages: str) -> bytes:
    """A PDF whose pages each show one line of text, or none for an empty string."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for line in pages:
        content = f"BT /F1 12 Tf 72 720 Td ({line}) Tj ET" if line else ""
        objects.append(f"<< /Length {len(content)} >>\nstream\n{content}\nendstream")
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {len(objects)} 0 R >>"
        )
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def archived(engine: Engine, url: str) -> bytes:
    with engine.connect() as connection:
        body: bytes = connection.execute(
            text("SELECT body FROM raw_response WHERE url = :url"), {"url": url}
        ).scalar_one()
    return body


def test_only_the_back_cover_of_a_bills_text_is_archived(engine: Engine) -> None:
    # Made-up texts: no real Bill or person.
    url = TEXTS + "LSBillTexts/Asintroduced/example.pdf?source=legislation"
    scan = TEXTS + "LSBillTexts/Asintroduced/scan.pdf?source=legislation"
    error_page = TEXTS + "LSBillTexts/Asintroduced/missing.pdf?source=legislation"
    when = datetime(2026, 12, 18, 9, tzinfo=IST)
    site = Site(
        engine,
        SavedResponse(url, when, 200, content=pdf("A BILL to try things out.", "(Shri Nemo Example, Minister of Tests)")),
        SavedResponse(scan, when, 200, content=pdf("A BILL to try things out.", "")),
        SavedResponse(error_page, when, 200, content=b"<html>Not found</html>"),
    )
    client = site.client(READ)

    assert client.bill_text(url).value == "(Shri Nemo Example, Minister of Tests)"
    assert json.loads(archived(engine, url)) == {"back_cover": "(Shri Nemo Example, Minister of Tests)"}
    assert client.bill_text(scan).value is None
    assert json.loads(archived(engine, scan)) == {"back_cover": None}
    with pytest.raises(ShapeChanged, match="not a PDF"):
        client.bill_text(error_page)
    assert archived(engine, error_page) == b""
    with pytest.raises(ShapeChanged, match="not on sansad.in"):
        client.bill_text("https://example.com/bill.pdf")


def made_up_bill(passed: bool = False, assented: bool = False) -> BillRecord:
    """A Bill no one introduced, passed by both Houses or assented to as asked."""
    return BillRecord(
        house=House.LOK_SABHA,
        number="1",
        year=2025,
        title="The Example Bill, 2025",
        kind=BillKind.GOVERNMENT,
        category=None,
        ministry=None,
        introduced_by=None,
        introduced=date(2025, 1, 1),
        passed_lok_sabha=date(2025, 2, 1) if passed or assented else None,
        passed_rajya_sabha=date(2025, 3, 1) if passed or assented else None,
        assented=date(2025, 4, 1) if assented else None,
        act_number=None,
        act_year=None,
        status=BillStatus.PENDING,
        documents=(),
    )


P, A = BillStatus.PASSED, BillStatus.ASSENTED


@pytest.mark.parametrize(
    ("given", "bill", "status", "doubt"),
    [
        # A status that lags behind the Bill's own dates is moved on, and reported.
        ({P}, made_up_bill(assented=True), A, "its status is given as passed, but it has an assent date; it is shown as assented"),
        ({BillStatus.PENDING}, made_up_bill(passed=True), P, "its status is given as pending, but both Houses passed it; it is shown as passed"),
        ({P, A}, made_up_bill(assented=True), A, None),
        # A status further on than its dates can show stands as given.
        ({BillStatus.REPEALED}, made_up_bill(assented=True), BillStatus.REPEALED, None),
        ({BillStatus.WITHDRAWN}, made_up_bill(passed=True), BillStatus.WITHDRAWN, None),
        ({A}, made_up_bill(passed=True), A, None),
        # Entries that disagree, with no dates to settle them.
        (
            {BillStatus.LAPSED, BillStatus.PENDING},
            made_up_bill(),
            None,
            "its entries give the statuses lapsed and pending, and its dates do not settle which; no status is shown",
        ),
    ],
)  # fmt: skip
def test_a_status_that_lags_behind_the_bills_dates_is_moved_on_and_any_other_stands(
    given: set[BillStatus], bill: BillRecord, status: BillStatus | None, doubt: str | None
) -> None:
    assert settle_status(given, bill) == (status, doubt)
