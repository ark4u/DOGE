"""The database schema. Migrations in migrations/versions/ create it; this module is
how the loader and the read API name its tables."""

from __future__ import annotations

from datetime import date

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Engine,
    ForeignKey,
    Identity,
    Integer,
    LargeBinary,
    MetaData,
    SmallInteger,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
)

metadata = MetaData()

# Every sansad.in response, as it came: the debugging record and the source of
# test fixtures (ADR 0003). Append-only.
raw_response = Table(
    "raw_response",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("url", Text, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
    Column("status", Integer, nullable=False),
    Column("body", LargeBinary, nullable=False),
)

# Where each record type was last loaded from, and when: its "data up to" date.
# One row per record type, named by the constants and the function below the table.
record_source = Table(
    "record_source",
    metadata,
    Column("record_type", Text, primary_key=True),
    Column("url", Text, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
)

SITTING_DAYS = "sitting_day"
MEMBERS = "member"
VACANT_CONSTITUENCIES = "vacant_constituency"
# The Council of Ministers, and the page of each Office the House elects or recognises.
MINISTERS = "minister"
SPEAKER = "speaker"
DEPUTY_SPEAKER = "deputy_speaker"
LEADER_OF_THE_OPPOSITION = "leader_of_the_opposition"
# The Bills list, as of its earliest page read in a load.
BILLS = "bill"


def debate_dates_source(session: int) -> str:
    """Each Session's debate dates are read on their own, so each has its own row."""
    return f"debate_dates/{session}"


def attendance_source(day: date) -> str:
    """Each Sitting's attendance is read on its own, so each has its own row."""
    return f"attendance/{day.isoformat()}"


# All the Sittings' attendance rows: the prefix every attendance_source shares.
ATTENDANCE_SOURCES = "attendance/"


def questions_source(mpsno: int, session: int | None = None) -> str:
    """Each Member's list of Questions is read on its own, so each has its own row: for
    their whole list, or for their list of one Session."""
    return f"questions/{mpsno}" if session is None else f"{questions_session_sources(session)}{mpsno}"


def questions_session_sources(session: int) -> str:
    """The start shared by the rows of the Members' lists of one Session."""
    return f"{QUESTIONS_SESSION_SOURCES}{session}/"


# All the Members' lists of Questions: the prefix every questions_source shares.
QUESTIONS_SOURCES = "questions/"
QUESTIONS_SESSION_SOURCES = "questions/session-"


def day_papers_source(day: date) -> str:
    """Each day's calendar of papers is read on its own, so each has its own row."""
    return f"day_papers/{day.isoformat()}"


def uncorrected_debates_source(day: date) -> str:
    """Each day's list of uncorrected debates is read on its own, so each has its own row."""
    return f"uncorrected_debates/{day.isoformat()}"


# The Lok Sabha's home page on sansad.in, whose settings give its live video's address.
LIVE_VIDEO = "live_video"


# A date on which the Lok Sabha is scheduled to sit, according to its official calendar.
# `held` says whether it sat, by its Session's debate dates: null while the day is still
# to come or its debates may not have been released yet.
# Its Sitting period is the one in sitting_period whose dates include it.
sitting_day = Table(
    "sitting_day",
    metadata,
    Column("lok_sabha", SmallInteger, primary_key=True),
    Column("date", Date, primary_key=True),
    Column("session", SmallInteger, nullable=False),
    Column("held", Boolean),
)

# A day on which the Lok Sabha sat: a date with debates, by its Session's debate dates.
# The calendar may not list it.
sitting = Table(
    "sitting",
    metadata,
    Column("lok_sabha", SmallInteger, primary_key=True),
    Column("date", Date, primary_key=True),
    Column("session", SmallInteger, nullable=False),
)

# One continuous stretch of a Session's Sittings. Its dates are the first and last of
# its Sittings and its Sitting days still to come, which can differ from the period
# the source states.
sitting_period = Table(
    "sitting_period",
    metadata,
    Column("lok_sabha", SmallInteger, primary_key=True),
    Column("session", SmallInteger, primary_key=True),
    Column("number", SmallInteger, primary_key=True),
    Column("first_date", Date, nullable=False),
    Column("last_date", Date, nullable=False),
)


# A Party, or Independent, as sansad.in names it.
party = Table(
    "party",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("name", Text, nullable=False, unique=True),
    Column("short_name", Text, nullable=False),
)

# A human being who takes part in the Lok Sabha: a Member, or a Minister who sits in
# the Rajya Sabha. sansad.in numbers each House's members apart: `mpsno` is the Lok
# Sabha's number, the same in every Lok Sabha, and `rs_mpsno` the Rajya Sabha's.
# Nothing personal is kept (ADR 0004).
person = Table(
    "person",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("mpsno", Integer, unique=True),
    Column("rs_mpsno", Integer, unique=True),
    Column("name", Text, nullable=False),
    # The Lok Sabhas they have served in; None for a Person the Member list does not name.
    Column("lok_sabhas", ARRAY(SmallInteger)),
    # Where sansad.in publishes the official photo; our own copy is in `photo`.
    Column("photo_url", Text),
    CheckConstraint("mpsno IS NOT NULL OR rs_mpsno IS NOT NULL", name="person_numbered"),
)

constituency = Table(
    "constituency",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("state", Text, nullable=False),
    Column("name", Text, nullable=False),
    UniqueConstraint("state", "name"),
)

# One Person holding one Constituency in a Lok Sabha. `sitting` says whether the
# Member was in sansad.in's list of sitting Members at the last load, and
# `listed_at` when that list last named them: the time their facts are from.
member = Table(
    "member",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("lok_sabha", SmallInteger, nullable=False),
    Column("mpsno", Integer, ForeignKey("person.mpsno"), nullable=False),
    Column("constituency_id", Integer, ForeignKey("constituency.id"), nullable=False),
    Column("slug", Text, nullable=False, unique=True),
    Column("sitting", Boolean, nullable=False),
    Column("listed_at", DateTime(timezone=True), nullable=False),
    # The day the Member's seat fell vacant, as their position history publishes it (a
    # death, resignation or disqualification), and when that history was fetched; null
    # while no single day is published. A Vacancy starts on it (#6).
    Column("vacated_on", Date),
    Column("vacated_fetched_at", DateTime(timezone=True)),
    UniqueConstraint("lok_sabha", "mpsno", "constituency_id"),
    CheckConstraint("(vacated_on IS NULL) = (vacated_fetched_at IS NULL)", name="member_vacated"),
)

# A Member's Party on the date of a load: Party history is built from these (ADR 0003).
party_snapshot = Table(
    "party_snapshot",
    metadata,
    Column("member_id", Integer, ForeignKey("member.id"), primary_key=True),
    Column("date", Date, primary_key=True),
    Column("party_id", Integer, ForeignKey("party.id"), nullable=False),
)

# A ministry of the Union government that a Minister answers for, or a department
# that answers to no ministry, such as the Department of Space.
ministry = Table(
    "ministry",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("slug", Text, nullable=False, unique=True),
    Column("name", Text, nullable=False),
)

# A dated position a Person holds (doge.offices.OfficeKind), from its first day to
# its last, or still held while `last_date` is None. `end_not_published` marks an Office
# that is over although its source publishes no last day: `last_date` is then None
# too, and no end date is ever guessed. A Minister's Office has a level
# and the Ministries in `office_ministry`. `source_url` is the sansad.in page that
# gives its dates, and `fetched_at` when it was read.
office = Table(
    "office",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("person_id", Integer, ForeignKey("person.id"), nullable=False),
    Column("kind", Text, nullable=False),
    Column("level", Text),
    Column("first_date", Date, nullable=False),
    Column("last_date", Date),
    Column("end_not_published", Boolean, nullable=False, server_default="false"),
    Column("source_url", Text, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "kind IN ('minister', 'speaker', 'deputy_speaker', 'leader_of_the_opposition')", name="office_kind"
    ),
    CheckConstraint("(kind = 'minister') = (level IS NOT NULL)", name="office_level"),
    CheckConstraint("last_date IS NULL OR last_date >= first_date", name="office_dates"),
    CheckConstraint("NOT end_not_published OR last_date IS NULL", name="office_end"),
)

office_ministry = Table(
    "office_ministry",
    metadata,
    Column("office_id", Integer, ForeignKey("office.id", ondelete="CASCADE"), primary_key=True),
    Column("ministry_id", Integer, ForeignKey("ministry.id"), primary_key=True),
)

# A Member's code in the attendance register for one Sitting, as the Lok Sabha
# Secretariat publishes it (doge.sansad.AttendanceCode). A Member's time in the House
# runs from their first to their last Sitting here. A Sitting whose list is not
# published yet has no rows.
attendance = Table(
    "attendance",
    metadata,
    Column("member_id", Integer, ForeignKey("member.id"), primary_key=True),
    Column("date", Date, primary_key=True),
    Column("code", Text, nullable=False),
    CheckConstraint("code IN ('S', 'S*', 'S#', 'NS', 'NS@', 'NR')", name="attendance_code"),
)

# One of a Sitting day's official papers (doge.sansad.PaperKind), as a link to the
# Secretariat's PDF: never a copy of it (ADR 0004). `part` tells apart papers of one kind
# on one day: a supplementary List of Business's number; the place of a second or later
# file listed as the day's List of Business or revised list ("2"); an uncorrected debate's
# hour ("11:00-12:00", IST) or "full_day"; it is empty for the others. `first_seen_at` is the
# fetch that first listed the paper, and stays when the Secretariat later puts another
# file in its place: `url` then changes, and `replaced_at` is the fetch that saw it.
# `found_late` marks a paper found on the first read of its day, after the day (a
# back-fill): its `first_seen_at` says nothing about when it came out, and is not shown.
day_paper = Table(
    "day_paper",
    metadata,
    Column("date", Date, primary_key=True),
    Column("kind", Text, primary_key=True),
    Column("part", Text, primary_key=True, server_default=""),
    Column("url", Text, nullable=False),
    Column("first_seen_at", DateTime(timezone=True), nullable=False),
    Column("replaced_at", DateTime(timezone=True)),
    Column("found_late", Boolean, nullable=False, server_default="false"),
    CheckConstraint(
        "kind IN ('list_of_business', 'revised_list_of_business', 'supplementary_list_of_business', "
        "'bulletin_1', 'bulletin_2', 'uncorrected_debate')",
        name="day_paper_kind",
    ),
)

# A House's live video, at the address sansad.in's own settings give for it. Its source
# is record_source's LIVE_VIDEO row.
live_video = Table(
    "live_video",
    metadata,
    Column("house", Text, primary_key=True),
    Column("url", Text, nullable=False),
)

# A Bill introduced in the 18th Lok Sabha, or introduced in the Rajya Sabha and taken up
# by the 18th Lok Sabha (ADR 0001): numbered by the House it was introduced in ("LS" or
# "RS") as that House writes it ("158", "LIV"). Its dates are those of its stages, each
# None until reached or when the source gives none; `status` is None when the source's
# statuses disagree and its dates do not settle them (doge.bills).
#
# Who is in charge of it, as the source names them, is `in_charge`: the Member in the
# Bills list for a Private Member's Bill, or the line on the back cover of a Government
# Bill's text. `in_charge_person_id` is the Person that name matches, None when it
# matches no one or more than one. `ministry` is the Ministry as the Bills list writes
# it, and `ministry_id` the one it matches. `fetched_at` is when the list was read.
bill = Table(
    "bill",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("slug", Text, nullable=False, unique=True),
    Column("house", Text, nullable=False),
    Column("number", Text, nullable=False),
    Column("year", SmallInteger, nullable=False),
    Column("title", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("category", Text),
    Column("ministry", Text),
    Column("ministry_id", Integer, ForeignKey("ministry.id")),
    Column("in_charge", Text),
    Column("in_charge_person_id", Integer, ForeignKey("person.id")),
    Column("introduced_date", Date, nullable=False),
    Column("passed_lok_sabha_date", Date),
    Column("passed_rajya_sabha_date", Date),
    Column("assented_date", Date),
    Column("act_number", Text),
    Column("act_year", SmallInteger),
    Column("status", Text),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("house", "number", "year"),
    CheckConstraint("house IN ('LS', 'RS')", name="bill_house"),
    CheckConstraint("kind IN ('government', 'private_member')", name="bill_kind"),
)

# The official texts and papers a Bill's entry links to (doge.sansad.BillDocument).
bill_document = Table(
    "bill_document",
    metadata,
    Column("bill_id", Integer, ForeignKey("bill.id", ondelete="CASCADE"), primary_key=True),
    Column("kind", Text, primary_key=True),
    Column("url", Text, nullable=False),
)

# The back covers of Government Bills' texts as introduced, by the text's address, read
# once for the Minister in charge; `back_cover` is None when it has no text to read.
bill_text = Table(
    "bill_text",
    metadata,
    Column("url", Text, primary_key=True),
    Column("back_cover", Text),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
)

# A Question put to a Ministry and answered on `answer_date`, numbered within its Session
# and type (doge.sansad.QuestionType). `ministry_as_given` is the Ministry as the source
# names it ("ATOMIC ENERGY"); `ministry_id` is the Ministry of that name, null when none
# is loaded under it. `askers_as_given` are the askers' names as printed, in order: text
# only, for checking. Who asked it is in `question_asker`. The subject is shown; the
# question and answer are linked (`pdf_url`, `pdf_url_hindi`), never stored (ADR 0004).
# `fetched_at` is the earliest fetch of a Member's list that gives it.
question = Table(
    "question",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("lok_sabha", SmallInteger, nullable=False),
    Column("session", SmallInteger, nullable=False),
    Column("type", Text, nullable=False),
    Column("number", Integer, nullable=False),
    Column("slug", Text, nullable=False, unique=True),
    Column("answer_date", Date, nullable=False),
    Column("subject", Text, nullable=False),
    Column("ministry_id", Integer, ForeignKey("ministry.id")),
    Column("ministry_as_given", Text, nullable=False),
    Column("askers_as_given", ARRAY(Text), nullable=False),
    Column("pdf_url", Text),
    Column("pdf_url_hindi", Text),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("lok_sabha", "session", "type", "number"),
    CheckConstraint("type IN ('STARRED', 'UNSTARRED')", name="question_type"),
)

# Every Member who asked a Question, matched by their official number: the Member whose
# own list of Questions on sansad.in includes it (ADR 0003). Each asker of a joint
# Question asked it.
question_asker = Table(
    "question_asker",
    metadata,
    Column("question_id", Integer, ForeignKey("question.id", ondelete="CASCADE"), primary_key=True),
    Column("member_id", Integer, ForeignKey("member.id"), primary_key=True),
)

# Our own copies of official Member photos, by the address they came from (ADR 0004).
photo = Table(
    "photo",
    metadata,
    Column("url", Text, primary_key=True),
    Column("media_type", Text, nullable=False),
    Column("content", LargeBinary, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
)


def make_engine(database_url: str) -> Engine:
    return create_engine(database_url, pool_pre_ping=True)
