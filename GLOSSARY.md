# Open Sabha

A neutral, sourced record of what the Indian Parliament and its Members do, written for citizens: past Sessions, sitting Members, and what is happening while a Session is underway. Open Sabha (खुली सभा) is the public name; DOGE is only the repository's working name (ADR 0006).

## Language

### Houses

**Lok Sabha**:
The directly elected House of Parliament, numbered by term: "the 18th Lok Sabha" runs from its first meeting after a general election until it is dissolved.
_Avoid_: Lower House

**Rajya Sabha**:
The House of Parliament whose members are elected by state legislators.
_Avoid_: Upper House

**Constituency**:
The geographic area that elects one Member to the Lok Sabha.
_Avoid_: seat (as a concept of its own)

**Vacancy**:
A period when a Constituency has no Member: from the seat falling vacant until the next Member's first Sitting.

### People

**Person**:
A human being who takes part in the Lok Sabha: a Member, or a Minister who sits in the Rajya Sabha. One Person can be a Member more than once or for more than one Constituency.
_Avoid_: politician, leader

**Member**:
One Person holding one Constituency in the Lok Sabha, from taking the oath until the seat falls vacant. "MP" is fine in on-screen text.
_Avoid_: representative, legislator

**Time in the House**:
A Member's period in the Lok Sabha as the official attendance lists give it: from their first to their last Sitting in them. A Member's figures are measured over it.

**Party**:
The political party a Member belongs to on a given date, or Independent; it can change during a Member's time in the House.
_Avoid_: alliance, bloc (these are not parties)

**Office**:
A dated position a Person holds: Minister, Speaker, Deputy Speaker or Leader of the Opposition.
_Avoid_: role, post

**Minister**:
A Person holding a ministerial Office (Prime Minister, Cabinet Minister, Minister of State (Independent Charge) or Minister of State) for one or more Ministries; may sit in either House. One Person can hold two levels at once, such as Minister of State (Independent Charge) of one Ministry and Minister of State in another.

**Ministry**:
A ministry of the Union government that a Minister answers for, or a department that answers to no ministry, such as the Department of Space; every Question is put to one Ministry.
_Avoid_: portfolio

### Time

**Session**:
The period from a House's first Sitting after it is summoned until it is prorogued; usually three a year (Budget, Monsoon, Winter). It can have more than one Sitting period.

**Sitting period**:
One continuous stretch of a Session's Sittings, ending when the House adjourns sine die or breaks for a Recess.

**Recess**:
The gap between two Sitting periods of the same Session.

**Sitting**:
One day on which a House meets.
_Avoid_: session (for a single day)

**Sitting day**:
A date on which a House is scheduled to sit, according to its official calendar.
_Avoid_: sitting in progress, live

**Session underway**:
Today falls inside one of a Session's Sitting periods.
_Avoid_: active session, live session

### Records

**Record**:
The sourced facts of what a Member did in the House: their Attendance, Questions, Bills and debate participation.
_Avoid_: scorecard, rating, report card

**Bill**:
A proposed law laid before Parliament.

**Government Bill**:
A Bill introduced by a Minister on behalf of the government.

**Private Member's Bill**:
A Bill introduced by a Member who is not a Minister.

**Question**:
A question put to a Ministry by one or more Members, together with the answering Minister's reply. Every Member named on a joint Question asked it. A starred Question is answered orally in the House; an unstarred Question is answered in writing.

**Debates**:
The Lok Sabha Secretariat's transcript of what is said at each Sitting, released the next day. The dates with Debates are the days the House sat; the calendar's Sitting days are only the plan.

**Uncorrected debate**:
The floor version of one hour of a Sitting's Debates, published as a PDF hour by hour during the day, and later one for the full day; Members' corrections come only in the final Debates.

**Day paper**:
One of a Sitting day's official papers, linked and never copied (ADR 0004): its List of Business (with any revised and supplementary lists), its Bulletins Part I and II, and its uncorrected debates. Each is shown with the time it was first seen, which is when it was found published, not when it was written; one found only after its day, such as on a back-fill, shows no such time.
_Avoid_: document (for these papers)

**Debate participation**:
A Member taking part in one item of business during a Sitting, such as a Bill debate, a Zero Hour matter or a Rule 377 matter; counted once per item.

**Attendance**:
Whether a Member signed the attendance register (on paper or by app) for a Sitting, or was not required to sign. It does not record presence in the chamber.
_Avoid_: presence

**House average**:
The average of a figure across the Members it applies to, each measured over their own time in the House.

**Not applicable**:
How a figure is shown for the Sittings on which a Member held an Office it does not apply to (a Minister asks no Questions, and the Speaker, who presides, asks none either): "not applicable while <Office>", never zero. Those Sittings are left out of the figure and of the House average.
