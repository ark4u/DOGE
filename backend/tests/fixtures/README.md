# Saved sansad.in responses

Tests and the browser test replay these instead of asking sansad.in. Each file holds a response's URL, fetch time, status and body. Tests build earlier or later states by editing a loaded copy in the test itself, so every edit is visible where it is used.

| File | URL (all `https://sansad.in/`) | Captured |
|---|---|---|
| `session-dates-2026-12-18.json` | `api_ls/business/AllLoksabhaAndSessionDates` | 18 Dec 2026, 09:24 IST |
| `members-2026-12-18.json` | `api_ls/member?loksabha=18&size=600&page=1&locale=en&sitting=1` (539 sitting Members) | 18 Dec 2026, 10:17 IST |
| `vacant-constituencies-2026-12-18.json` | `api_ls/member/vacantConstituency?loksabha=18&locale=en` (Basirhat, Shillong, Srinagar, Tamluk) | 18 Dec 2026, 10:17 IST |
| `photo-5814-stand-in.json` | the official photo address of Mani A (Dharmapuri) | not captured |

The Member list holds only the fields in `doge.sansad.MEMBER_FIELDS`. sansad.in's answer also carries personal phone numbers, email addresses, home addresses and family details; none of them are in this repository (ADR 0004). When this file was captured the other fields were dropped whole; the loader now keeps their names with null values in the raw archive, so a changed answer can be seen. Tests that need the personal fields add made-up ones (`test_personal_details.py`).

`photo-5814-stand-in.json` is the one response that is not real: its body (`body_base64`) is a plain grey 78×96 JPEG made for the tests, standing in for the official photo, so that no Member's photo is copied into the repository.
