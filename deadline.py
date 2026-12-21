#!/usr/bin/env python3
"""Deadline, Precisely: parse human deadline text into one unambiguous instant.

Precision lane entry for Code Olympics Winter Championship 2026.
Standard library only. Every accepted input is validated strictly: unknown
zones, impossible dates, ambiguous slash dates and trailing garbage all fail
loudly instead of being guessed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Fixed-offset abbreviations people actually write in deadline announcements.
# Ambiguous ones (CST, IST, BST...) are refused unless qualified, because
# guessing a zone is how deadlines get missed.
FIXED = {
    "UTC": 0, "GMT": 0, "Z": 0,
    "WIB": 7, "WITA": 8, "WIT": 9,          # Indonesia west/central/east
    "SGT": 8, "HKT": 8, "JST": 9, "KST": 9,
    "AEST": 10, "ACST": 9.5, "AWST": 8,
    "CET": 1, "CEST": 2, "EET": 2, "EEST": 3,
    "EST": -5, "EDT": -4, "PST": -8, "PDT": -7,
    "MST": -7, "MDT": -6, "AKST": -9, "AKDT": -8, "HST": -10,
    "AoE": -12,                              # Anywhere on Earth
}
AMBIGUOUS = {"CST", "IST", "BST", "AST", "SST", "NST", "ADT", "CDT"}
MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun",
     "jul", "aug", "sep", "oct", "nov", "dec"])}
MONTHS.update({"sept": 9, "january": 1, "february": 2, "march": 3,
               "april": 4, "june": 6, "july": 7, "august": 8,
               "september": 9, "october": 10, "november": 11, "december": 12})


class DeadlineError(ValueError):
    """Raised for any input we refuse to guess at."""


@dataclass(frozen=True)
class Deadline:
    instant: datetime          # always timezone-aware, stored in UTC
    source_zone: str           # how the zone was written by the author
    raw: str

    def in_zone(self, name: str) -> datetime:
        return self.instant.astimezone(resolve_zone(name)[0])

    def remaining(self, now: datetime) -> timedelta:
        if now.tzinfo is None:
            raise DeadlineError("now must be timezone-aware")
        return self.instant - now.astimezone(timezone.utc)

    def describe(self, now: datetime, zones=("UTC", "WIB")) -> dict:
        delta = self.remaining(now)
        secs = int(delta.total_seconds())
        sign = "-" if secs < 0 else ""
        secs = abs(secs)
        human = f"{sign}{secs // 86400}d {secs % 86400 // 3600:02d}h " \
                f"{secs % 3600 // 60:02d}m {secs % 60:02d}s"
        return {
            "input": self.raw,
            "source_zone": self.source_zone,
            "utc": self.instant.isoformat().replace("+00:00", "Z"),
            "epoch": int(self.instant.timestamp()),
            "zones": {z: self.in_zone(z).isoformat() for z in zones},
            "remaining_seconds": int(delta.total_seconds()),
            "remaining": human,
            "passed": delta.total_seconds() < 0,
        }


def resolve_zone(name: str) -> tuple[timezone | ZoneInfo, str]:
    """Return (tzinfo, label) or raise. Never guesses an ambiguous zone."""
    if not name:
        raise DeadlineError("missing timezone: refusing to assume one")
    if name in AMBIGUOUS:
        raise DeadlineError(
            f"ambiguous timezone {name!r}: write UTC offset or IANA name")
    if name in FIXED:
        return timezone(timedelta(hours=FIXED[name])), name
    m = re.fullmatch(r"(?:UTC|GMT)([+-])(\d{1,2})(?::?(\d{2}))?", name)
    if m:
        hours = int(m.group(2)) + int(m.group(3) or 0) / 60
        if hours > 14:
            raise DeadlineError(f"UTC offset out of range: {name!r}")
        sign = 1 if m.group(1) == "+" else -1
        return timezone(sign * timedelta(hours=hours)), name
    try:
        return ZoneInfo(name), name
    except (ZoneInfoNotFoundError, ValueError):
        raise DeadlineError(f"unknown timezone {name!r}") from None


def _time_parts(text: str) -> tuple[int, int, int]:
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?(?::(\d{2}))?\s*([AaPp][Mm])?", text)
    if not m:
        raise DeadlineError(f"unrecognised time {text!r}")
    hour, minute, second = int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)
    meridiem = m.group(4).upper() if m.group(4) else None
    if meridiem:
        if not 1 <= hour <= 12:
            raise DeadlineError(f"hour {hour} invalid with {meridiem}")
        hour = hour % 12 + (12 if meridiem == "PM" else 0)
    elif hour > 23:
        raise DeadlineError(f"hour out of range: {hour}")
    if minute > 59 or second > 59:
        raise DeadlineError(f"minute/second out of range in {text!r}")
    return hour, minute, second


def _build(year, month, day, time_text, zone_name, raw) -> Deadline:
    tz, label = resolve_zone(zone_name)
    hour, minute, second = _time_parts(time_text) if time_text else (23, 59, 59)
    try:
        local = datetime(year, month, day, hour, minute, second, tzinfo=tz)
    except ValueError as exc:
        raise DeadlineError(f"impossible date: {exc}") from None
    # Reject nonexistent local times (spring-forward gap) for IANA zones:
    # round-tripping through UTC must give back the same wall clock.
    back = local.astimezone(timezone.utc).astimezone(tz)
    if back.replace(tzinfo=None) != local.replace(tzinfo=None):
        raise DeadlineError("local time does not exist (DST gap)")
    return Deadline(local.astimezone(timezone.utc), label, raw)


ISO_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}:\d{2}(?::\d{2})?)"
    r"(Z|[+-]\d{2}:?\d{2}|[A-Za-z][A-Za-z0-9_+\-/]*)$")
DATE_ONLY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
NAMED_RE = re.compile(
    r"^(?:(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})|([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4}))"
    r"(?:\s+(?:at\s+)?(\d{1,2}(?::\d{2})?(?::\d{2})?\s*(?:[AaPp][Mm])?))?"
    r"\s+([A-Za-z][A-Za-z0-9_+\-/]*)$")
REL_RE = re.compile(r"^in\s+(\d+)\s*(m|min|mins|minutes?|h|hours?|d|days?|w|weeks?)$", re.I)


def parse(text: str, now: datetime | None = None) -> Deadline:
    """Parse one deadline. Supported: ISO 8601 with offset/zone, named-month
    dates with a zone, date-only (end of day UTC, stated loudly), and
    relative 'in N hours' against an aware `now`."""
    if not isinstance(text, str) or not text.strip():
        raise DeadlineError("empty input")
    raw = text.strip()
    if "/" in raw and not re.search(r"[A-Za-z]+/[A-Za-z_]+$", raw):
        raise DeadlineError("slash dates are ambiguous: use ISO or month name")

    m = ISO_RE.match(raw)
    if m:
        year, month, day, time_text, zone = m.groups()
        if re.fullmatch(r"[+-]\d{2}:?\d{2}", zone):
            sign, hh, mm = zone[0], int(zone[1:3]), int(zone[-2:])
            if hh > 14 or mm > 59:
                raise DeadlineError(f"UTC offset out of range: {zone}")
            zone = f"UTC{sign}{hh}:{mm:02d}"
        return _build(int(year), int(month), int(day), time_text, zone, raw)

    m = DATE_ONLY_RE.match(raw)
    if m:
        year, month, day = (int(g) for g in m.groups())
        return _build(year, month, day, None, "UTC", raw)

    m = NAMED_RE.match(raw)
    if m:
        d1, mon1, y1, mon2, d2, y2, time_text, zone = m.groups()
        month_name = (mon1 or mon2).lower()
        if month_name not in MONTHS:
            raise DeadlineError(f"unknown month {month_name!r}")
        return _build(int(y1 or y2), MONTHS[month_name], int(d1 or d2),
                      time_text, zone, raw)

    m = REL_RE.match(raw)
    if m:
        if now is None or now.tzinfo is None:
            raise DeadlineError("relative deadline needs an aware 'now'")
        amount, unit = int(m.group(1)), m.group(2).lower()
        minutes = {"m": 1, "min": 1, "mins": 1, "minute": 1, "minutes": 1,
                   "h": 60, "hour": 60, "hours": 60, "d": 1440, "day": 1440,
                   "days": 1440, "w": 10080, "week": 10080, "weeks": 10080}[unit]
        instant = now.astimezone(timezone.utc) + timedelta(minutes=amount * minutes)
        return Deadline(instant, "relative", raw)

    raise DeadlineError(f"unrecognised deadline format: {raw!r}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("deadline", nargs="+", help="deadline text, e.g. '21 Dec 2026 18:00 UTC'")
    ap.add_argument("--now", help="ISO instant to measure from (default: now)")
    ap.add_argument("--zones", default="UTC,WIB",
                    help="comma-separated zones to also show")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)
    try:
        now = parse(args.now).instant if args.now else datetime.now(timezone.utc)
        result = parse(" ".join(args.deadline), now=now)
        zones = tuple(z.strip() for z in args.zones.split(",") if z.strip())
        info = result.describe(now, zones)
    except DeadlineError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(info, indent=2))
    else:
        print(f"{info['input']}  ->  {info['utc']}  (epoch {info['epoch']})")
        for zone, value in info["zones"].items():
            print(f"  {zone}: {value}")
        state = "PASSED by" if info["passed"] else "remaining"
        print(f"  {state}: {info['remaining'].lstrip('-')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
