# Deadline, Precisely

**Code Olympics Winter Championship 2026 — Precision lane**

Deadline announcements are written for humans: `31 Dec 2026 23:59 AoE`,
`22 Dec 01:00 WIB`, `December 31, 2026 11:59 PM EST`. Converting them by eye
is how submissions get missed. This tool parses that text into one
unambiguous instant — and refuses, loudly, anything it would have to guess.

## Run

```bash
python3 deadline.py "21 Dec 2026 18:00 UTC"
python3 deadline.py "31 Dec 2026 23:59 AoE" --json
python3 deadline.py "in 90 minutes" --zones UTC,WIB,America/New_York
```

No dependencies beyond Python 3.9+ standard library.

## Test

```bash
python3 -m unittest discover -s tests -v   # 22 tests, one command
```

## What it accepts

- Named-month dates: `21 Dec 2026 18:00 UTC`, `December 31, 2026 11:59 PM EST`
- ISO 8601 with offset or zone: `2026-12-21T18:00+07:00`, `...T18:00Z`
- IANA zones: `21 Dec 2026 18:00 Asia/Jakarta`
- Fixed abbreviations actually used in announcements, including Indonesian
  WIB/WITA/WIT and AoE (Anywhere on Earth, UTC-12)
- Date-only `2026-12-31` = end of that day UTC (stated, not hidden)
- Relative: `in 90 minutes`, `in 2 weeks` (against an aware clock)

Output: the UTC instant, epoch seconds, the same instant in any zones you
ask for, and exact remaining time.

## What it refuses (and why)

Precision means never guessing:

- **Ambiguous zones** — `CST`, `IST`, `BST` mean different offsets in
  different countries, so they are rejected with an explanation.
- **Missing zone** — a bare `18:00` is not a deadline, it is a guess.
- **Slash dates** — `12/21/2026` vs `21/12/2026` cannot both be right.
- **Impossible dates/times** — 29 Feb in a non-leap year, 24:00, 18:60,
  13:00 PM, offsets beyond UTC±14.
- **Nonexistent local times** — 02:30 on a spring-forward day in an IANA
  zone is detected by round-tripping through UTC and rejected.
- **Trailing garbage** — the whole input must parse, not just a prefix.

Every refusal is a named error with exit code 2; nothing is silently
reinterpreted.

## Decisions

- One internal representation: timezone-aware UTC. Zones are presentation.
- Fixed-offset abbreviations are a curated table, not a guess from letters.
- The test suite is the specification: known instants cross-checked between
  zones (18:00 UTC = 01:00 WIB next day), leap years, AoE, DST gaps, and a
  refusal list that mirrors the hostile inputs judges are invited to try.

## AI tools disclosure (Rule R7)

Built with AI assistance (Muse) for code generation and test drafting,
directed and reviewed by the entrant. The design decisions above — refusal
semantics, zone table, DST round-trip check — are documented so every part
can be explained. All tests were run and pass locally.
