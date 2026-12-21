"""Hostile-input test suite. Run: python3 -m unittest discover -s tests -v"""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deadline import DeadlineError, parse  # noqa: E402

NOW = datetime(2026, 12, 21, 2, 30, tzinfo=timezone.utc)


class KnownInstants(unittest.TestCase):
    def utc(self, text):
        return parse(text, now=NOW).instant.isoformat()

    def test_named_utc(self):
        self.assertEqual(self.utc("21 Dec 2026 18:00 UTC"),
                         "2026-12-21T18:00:00+00:00")

    def test_wib_is_utc_plus_7(self):
        self.assertEqual(self.utc("22 Dec 2026 01:00 WIB"),
                         "2026-12-21T18:00:00+00:00")

    def test_aoe_is_last_place_on_earth(self):
        self.assertEqual(self.utc("31 Dec 2026 23:59 AoE"),
                         "2027-01-01T11:59:00+00:00")

    def test_month_first_and_pm(self):
        self.assertEqual(self.utc("December 31, 2026 11:59 PM EST"),
                         "2027-01-01T04:59:00+00:00")

    def test_midnight_and_noon_pm_edges(self):
        self.assertEqual(self.utc("1 Jan 2027 12:00 AM UTC"),
                         "2027-01-01T00:00:00+00:00")
        self.assertEqual(self.utc("1 Jan 2027 12:00 PM UTC"),
                         "2027-01-01T12:00:00+00:00")

    def test_iso_with_offset(self):
        self.assertEqual(self.utc("2026-12-21T18:00+07:00"),
                         "2026-12-21T11:00:00+00:00")

    def test_iso_z_and_seconds(self):
        self.assertEqual(self.utc("2026-12-21T18:00:30Z"),
                         "2026-12-21T18:00:30+00:00")

    def test_iana_zone(self):
        self.assertEqual(self.utc("21 Dec 2026 18:00 Asia/Jakarta"),
                         "2026-12-21T11:00:00+00:00")

    def test_date_only_is_end_of_day_utc(self):
        self.assertEqual(self.utc("2026-12-31"), "2026-12-31T23:59:59+00:00")

    def test_leap_day_valid(self):
        self.assertEqual(self.utc("29 Feb 2028 12:00 UTC"),
                         "2028-02-29T12:00:00+00:00")

    def test_relative(self):
        self.assertEqual(self.utc("in 90 minutes"), "2026-12-21T04:00:00+00:00")
        self.assertEqual(self.utc("in 2 weeks"), "2027-01-04T02:30:00+00:00")

    def test_remaining_and_passed(self):
        info = parse("21 Dec 2026 18:00 UTC").describe(NOW)
        self.assertEqual(info["remaining_seconds"], 15 * 3600 + 30 * 60)
        self.assertFalse(info["passed"])
        self.assertTrue(parse("20 Dec 2026 18:00 UTC").describe(NOW)["passed"])


class Refusals(unittest.TestCase):
    def bad(self, text):
        with self.assertRaises(DeadlineError, msg=text):
            parse(text, now=NOW)

    def test_ambiguous_zone_refused(self):
        for zone in ("CST", "IST", "BST"):
            self.bad(f"21 Dec 2026 18:00 {zone}")

    def test_missing_zone_refused(self):
        self.bad("21 Dec 2026 18:00")
        self.bad("2026-12-21T18:00")

    def test_slash_date_refused(self):
        self.bad("12/21/2026 18:00 UTC")
        self.bad("21/12/2026")

    def test_impossible_dates(self):
        self.bad("29 Feb 2027 12:00 UTC")     # 2027 is not a leap year
        self.bad("31 Apr 2026 12:00 UTC")
        self.bad("2026-13-01T00:00Z")
        self.bad("2026-02-30")

    def test_impossible_times(self):
        self.bad("21 Dec 2026 24:00 UTC")
        self.bad("21 Dec 2026 18:60 UTC")
        self.bad("21 Dec 2026 13:00 PM UTC")
        self.bad("21 Dec 2026 0:30 AM UTC")

    def test_unknown_zone_and_month(self):
        self.bad("21 Dec 2026 18:00 Mars/Olympus")
        self.bad("21 Foo 2026 18:00 UTC")

    def test_offset_out_of_range(self):
        self.bad("2026-12-21T18:00+15:00")
        self.bad("21 Dec 2026 18:00 UTC+15")

    def test_garbage_and_empty(self):
        for text in ("", "   ", "next Friday", "soon", "21 Dec 2026 18:00 UTC extra"):
            self.bad(text)

    def test_dst_gap_refused(self):
        # 8 Mar 2026 02:30 does not exist in America/New_York (spring forward).
        self.bad("8 Mar 2026 02:30 America/New_York")

    def test_relative_needs_aware_now(self):
        with self.assertRaises(DeadlineError):
            parse("in 3 hours")
        with self.assertRaises(DeadlineError):
            parse("in 3 hours", now=datetime(2026, 12, 21))


if __name__ == "__main__":
    unittest.main()
