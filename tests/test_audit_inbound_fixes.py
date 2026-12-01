"""Regression tests for the 2026-11-30 inbound audit fixes (F01-F08, F13, F16)."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import pandas as pd

import data_reader
import notes_manager
import overrides_manager
import storage_manager


class _SharedDirCase(unittest.TestCase):
    def setUp(self):
        self._old_shared = os.environ.get("FLOW_SHARED_STATE_DIR")
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        os.environ["FLOW_SHARED_STATE_DIR"] = str(self.dir)
        notes_manager._cache.update({"mtime": None, "data": {}})
        overrides_manager._cache.update({"mtime": None, "data": {}})
        storage_manager._last_good["data"] = {}

    def tearDown(self):
        if self._old_shared is None:
            os.environ.pop("FLOW_SHARED_STATE_DIR", None)
        else:
            os.environ["FLOW_SHARED_STATE_DIR"] = self._old_shared
        self._tmp.cleanup()


class SharedStateReadErrorTests(_SharedDirCase):
    """F01: an unreadable shared JSON must never be overwritten with one entry."""

    def test_unreadable_stored_file_refuses_write_and_keeps_content(self):
        storage_manager.set_stored("A1", True, {"awb": "A1"})
        path = storage_manager.get_storage_path()
        half_written = path.read_text(encoding="utf-8")[:-5]
        path.write_text(half_written, encoding="utf-8")

        with self.assertRaises(storage_manager.SharedStateReadError):
            storage_manager.set_stored("B2", True, {"awb": "B2"})
        with self.assertRaises(storage_manager.SharedStateReadError):
            storage_manager.mark_many_stored({"C3": {"awb": "C3"}})

        self.assertEqual(path.read_text(encoding="utf-8"), half_written)
        self.assertFalse(storage_manager._lock_path().exists())

    def test_read_path_keeps_last_good_state_on_transient_error(self):
        storage_manager.set_stored("A1", True, {"awb": "A1"})
        self.assertEqual(storage_manager.get_stored_awbs(), {"A1"})
        storage_manager.get_storage_path().write_text("{", encoding="utf-8")
        self.assertEqual(storage_manager.get_stored_awbs(), {"A1"})

    def test_missing_file_is_a_legit_empty_state(self):
        self.assertEqual(storage_manager.load_stored(), {})
        changed, is_stored, awbs = storage_manager.set_stored("A1", True, {})
        self.assertTrue(changed and is_stored)
        self.assertEqual(awbs, {"A1"})

    def test_notes_write_refused_and_error_not_cached(self):
        notes_manager.add_note("A1", "első")
        notes_manager.add_note("A2", "második")
        self.assertEqual(set(notes_manager.get_all_notes()), {"A1", "A2"})
        path = notes_manager.get_notes_path()
        path.write_text("[not json", encoding="utf-8")

        with self.assertRaises(storage_manager.SharedStateReadError):
            notes_manager.add_note("A3", "harmadik")
        self.assertEqual(path.read_text(encoding="utf-8"), "[not json")
        # Last good copy is served, and the broken read is not cached.
        self.assertEqual(set(notes_manager.get_all_notes()), {"A1", "A2"})
        path.write_text(json.dumps({"A9": [{"id": "x", "text": "t"}]}), encoding="utf-8")
        os.utime(path, (path.stat().st_atime, path.stat().st_mtime + 5))
        self.assertEqual(set(notes_manager.get_all_notes()), {"A9"})

    def test_overrides_write_refused_on_unreadable_file(self):
        ok, _ = overrides_manager.set_override("A1", "lmp", "X")
        self.assertTrue(ok)
        path = overrides_manager.get_overrides_path()
        path.write_text("{", encoding="utf-8")
        with self.assertRaises(storage_manager.SharedStateReadError):
            overrides_manager.set_override("A2", "lmp", "Y")
        self.assertEqual(path.read_text(encoding="utf-8"), "{")
        self.assertEqual(set(overrides_manager.get_all_overrides()), {"A1"})


class SetStoredIdempotencyTests(_SharedDirCase):
    """F05: a stale or repeated click must not flip the state back."""

    def test_repeated_store_click_is_noop(self):
        first = storage_manager.set_stored("A1", True, {"awb": "A1"})
        second = storage_manager.set_stored("A1", True, {"awb": "A1"})
        self.assertEqual(first[:2], (True, True))
        self.assertEqual(second[:2], (False, True))
        self.assertEqual(storage_manager.get_stored_awbs(), {"A1"})

    def test_unstore_of_already_unstored_is_noop(self):
        changed, is_stored, awbs = storage_manager.set_stored("A1", False)
        self.assertEqual((changed, is_stored, awbs), (False, False, set()))
        storage_manager.set_stored("A1", True, {})
        changed, is_stored, _ = storage_manager.set_stored("A1", False)
        self.assertEqual((changed, is_stored), (True, False))


class RestTextParsingTests(unittest.TestCase):
    """F02: Hungarian dotted times and durations in column M."""

    checkin = datetime(2026, 11, 30, 6, 0)
    now = datetime(2026, 11, 30, 12, 0)

    def parse(self, text, now=None):
        return data_reader._parse_rest_text(text, self.checkin, now=now or self.now)

    def test_dotted_time_with_ig_is_a_time_not_a_date(self):
        self.assertEqual(self.parse("pihenő 14.30-ig"), (True, datetime(2026, 11, 30, 14, 30)))
        self.assertEqual(self.parse("pihen 9.30-ig"), (True, datetime(2026, 11, 30, 9, 30)))

    def test_date_plus_clock_time_uses_both(self):
        # The year follows "now" (±200 days), so only month/day/time is fixed.
        for text, expected in (("pihenő 12.01 08:00", (12, 1, 8, 0)),
                               ("szünet 11.30 16:00", (11, 30, 16, 0))):
            flag, end = self.parse(text)
            self.assertTrue(flag)
            self.assertEqual((end.month, end.day, end.hour, end.minute), expected, text)

    def test_duration_is_added_to_checkin(self):
        self.assertEqual(self.parse("pihenő 8 óra"), (True, datetime(2026, 11, 30, 14, 0)))
        self.assertEqual(self.parse("pihenő 45 perc"), (True, datetime(2026, 11, 30, 6, 45)))
        self.assertEqual(data_reader._parse_rest_text("pihenő 8 óra", None), (True, None))

    def test_existing_forms_still_work(self):
        self.assertEqual(self.parse("pihenő 14:30-ig"), (True, datetime(2026, 11, 30, 14, 30)))
        self.assertEqual(self.parse("pihenő 16-ig"), (True, datetime(2026, 11, 30, 16, 0)))
        self.assertEqual(self.parse("pihenő"), (True, None))
        self.assertEqual(self.parse("megjegyzés 14.30"), (False, None))

    def test_date_without_time_invents_no_end(self):
        self.assertEqual(self.parse("pihenő 12.01"), (True, None))

    def test_unit_before_ig_is_an_end_time_not_a_duration(self):
        # "-ig" = until that clock time, even with an "h"/"óra" unit in between.
        self.assertEqual(self.parse("pihenő 9h-ig"), (True, datetime(2026, 11, 30, 9, 0)))
        self.assertEqual(self.parse("pihenő 16 óráig"), (True, datetime(2026, 11, 30, 16, 0)))

    def test_clock_time_stays_on_checkin_day_the_next_day(self):
        # A rest that ended on the arrival day must not turn active again.
        next_day = datetime(2026, 12, 1, 11, 0)
        for text, expected in (("pihenő 14.30-ig", datetime(2026, 11, 30, 14, 30)),
                               ("pihenő 16-ig", datetime(2026, 11, 30, 16, 0)),
                               ("pihen 9.30-ig", datetime(2026, 11, 30, 9, 30)),
                               ("pihenő 8 óra", datetime(2026, 11, 30, 14, 0))):
            self.assertEqual(self.parse(text, now=next_day), (True, expected), text)

    def test_clock_time_before_late_checkin_rolls_to_next_day(self):
        late = datetime(2026, 11, 30, 22, 0)
        result = data_reader._parse_rest_text("pihenő 6-ig", late, now=datetime(2026, 12, 1, 3, 0))
        self.assertEqual(result, (True, datetime(2026, 12, 1, 6, 0)))

    def test_clock_time_without_checkin_follows_today(self):
        parse = data_reader._parse_rest_text
        self.assertEqual(parse("pihenő 14.30-ig", None, now=datetime(2026, 12, 1, 10, 0)),
                         (True, datetime(2026, 12, 1, 14, 30)))
        self.assertEqual(parse("pihenő 6-ig", None, now=datetime(2026, 12, 1, 23, 0)),
                         (True, datetime(2026, 12, 2, 6, 0)))


class SerialDateGuardTests(unittest.TestCase):
    """F03: 1899/1900 placeholders are missing values, not real dates."""

    def test_zero_and_far_serials_are_rejected(self):
        self.assertIsNone(data_reader._serial_to_dt_valid(0))
        self.assertIsNone(data_reader._serial_to_dt_valid(1))
        self.assertIsNone(data_reader._serial_to_dt_valid(80000))  # ~2119
        self.assertIsNone(data_reader._serial_to_dt_valid(None))
        self.assertIsNone(data_reader._serial_to_dt_valid("x"))

    def test_real_serial_converts(self):
        self.assertEqual(data_reader._serial_to_dt_valid(46000.5), datetime(2025, 12, 9, 12, 0))

    def test_time_band_offsets_ignore_placeholder_serials(self):
        now = datetime(2026, 11, 30, 10, 0)
        epoch = datetime(1899, 12, 30)
        today_serial = (now - epoch).total_seconds() / 86400
        offsets = data_reader._time_band_day_offsets(
            now, epoch, pd.Series([0.0, today_serial - 2, None]))
        self.assertEqual(offsets, [2, 0])


class TextNumberTests(unittest.TestCase):
    """F04: weights stored as text are parsed, not zeroed."""

    def test_to_number_variants(self):
        cases = {
            "125.5": 125.5, "125,5": 125.5, "1 200": 1200.0,
            "1 200,5": 1200.5, "1.234,5": 1234.5, "1,234.5": 1234.5,
            " 42 ": 42.0, 17: 17.0, 3.5: 3.5,
        }
        for raw, expected in cases.items():
            self.assertAlmostEqual(data_reader._to_number(raw), expected, msg=repr(raw))
        for raw in (None, "", "abc", float("nan"), True):
            self.assertIsNone(data_reader._to_number(raw), msg=repr(raw))

    def test_series_parsing_keeps_numbers_and_fixes_text(self):
        out = data_reader._to_number_series(pd.Series([10, "125,5", None, "x", "1 000"], dtype=object))
        self.assertEqual(out.fillna(-1).tolist(), [10.0, 125.5, -1.0, -1.0, 1000.0])


class TrendLmpTests(unittest.TestCase):
    """F13: an empty LMP cell must not become a 'None' series."""

    def test_empty_lmp_is_not_a_series(self):
        raw = pd.DataFrame({
            "noa_raw": [46000.0, 46000.0],
            "weight": [100.0, 50.0],
            "lmp": ["TEMU", None],
            "awb": ["123-1", "123-2"],
        })
        trend = data_reader._compute_trend(raw)
        cols = trend["day"]["lmp"]["cols"]
        self.assertIn("TEMU", cols)
        self.assertNotIn("None", cols)


class PalletPrefixIndexTests(unittest.TestCase):
    """F16: prefix fallback prefers the row with driver_checkin."""

    def test_prefers_checkin_row_and_matches_startswith(self):
        no_ci = {"awb": "111-222-1", "driver_checkin": None}
        with_ci = {"awb": "111-222-2", "driver_checkin": datetime(2026, 11, 30, 6, 0)}
        index = data_reader._pallet_prefix_index({"111-222-1": no_ci, "111-222-2": with_ci})
        self.assertIs(index["111-222"], with_ci)
        self.assertIn("111", index)  # same as "111-222-2".startswith("111-")
        self.assertNotIn("", index)
        self.assertNotIn("111-22", index)


if __name__ == "__main__":
    unittest.main()


class StoredFlagsConcurrencyTests(unittest.TestCase):
    """F06/F07: stored-state publication versus a concurrent refresh."""

    def setUp(self):
        import data_cache
        self.dc = data_cache
        with data_cache._lock:
            self.saved_state = dict(data_cache._state)

    def tearDown(self):
        with self.dc._lock:
            self.dc._state.clear()
            self.dc._state.update(self.saved_state)

    def test_update_stored_flags_redoes_work_when_df_replaced_meanwhile(self):
        dc = self.dc
        old_df = pd.DataFrame([{"awb": "OLD"}])
        new_df = pd.DataFrame([{"awb": "NEW"}])
        with dc._lock:
            dc._state["df"] = old_df
        calls = []

        def fake_priorities(df):
            calls.append(df["awb"].iloc[0])
            if len(calls) == 1:
                with dc._lock:  # a refresh publishes while we compute
                    dc._state["df"] = new_df
            return df.assign(done=True)

        with mock.patch.object(dc, "apply_priorities", side_effect=fake_priorities), \
                mock.patch.object(dc.overrides_manager, "apply_overrides_to_df", side_effect=lambda d: d), \
                mock.patch.object(dc, "_apply_stored_state", side_effect=lambda d, s: d), \
                mock.patch.object(dc.storage_manager, "get_stored_awbs", return_value=set()):
            dc.update_stored_flags(set())

        self.assertEqual(calls, ["OLD", "NEW"])
        self.assertEqual(dc.get_state()["df"]["awb"].tolist(), ["NEW"])
        self.assertTrue(dc.get_state()["df"]["done"].all())

    def test_refresh_reapplies_stored_state_changed_during_read(self):
        dc = self.dc
        result = (pd.DataFrame([{"awb": "A1"}]), {}, {}, [], {}, set(), [])
        with mock.patch.object(dc.storage_manager, "get_storage_mtime", side_effect=[1.0, 2.0]), \
                mock.patch.object(dc.storage_manager, "get_stored_awbs", return_value=set()), \
                mock.patch.object(dc.overrides_manager, "apply_overrides_to_df", side_effect=lambda d: d), \
                mock.patch.object(dc, "_apply_stored_state", side_effect=lambda d, s: d), \
                mock.patch.object(dc, "apply_priorities", side_effect=lambda d: d), \
                mock.patch.object(dc.notes_manager, "cleanup_missing"), \
                mock.patch.object(dc.storage_manager, "cleanup_expired", return_value=0), \
                mock.patch.object(dc, "_save_dashboard_cache"), \
                mock.patch.object(dc, "_source_signature", return_value={}), \
                mock.patch.object(dc, "update_stored_flags") as reapply:
            self.assertTrue(dc._apply_read_result(result, first=False))
        reapply.assert_called_once_with()

    def test_auto_unstore_failure_does_not_block_publication(self):
        dc = self.dc
        result = (pd.DataFrame([{"awb": "A1"}]), {}, {}, [], {}, {"A1"}, [])
        with mock.patch.object(dc.storage_manager, "get_storage_mtime", return_value=1.0), \
                mock.patch.object(dc.storage_manager, "get_stored_awbs", return_value={"A1"}), \
                mock.patch.object(dc.storage_manager, "mark_unstored",
                                  side_effect=storage_manager.SharedStateReadError("locked")), \
                mock.patch.object(dc.overrides_manager, "apply_overrides_to_df", side_effect=lambda d: d), \
                mock.patch.object(dc, "_apply_stored_state", side_effect=lambda d, s: d), \
                mock.patch.object(dc, "apply_priorities", side_effect=lambda d: d), \
                mock.patch.object(dc.notes_manager, "cleanup_missing"), \
                mock.patch.object(dc.storage_manager, "cleanup_expired", return_value=0), \
                mock.patch.object(dc, "_save_dashboard_cache"), \
                mock.patch.object(dc, "_source_signature", return_value={}):
            self.assertTrue(dc._apply_read_result(result, first=False))


class ShiftSnapshotTests(unittest.TestCase):
    """F08: Betárolt snapshots follow the 20-08 shift, not the calendar day."""

    def test_night_shift_keeps_items_from_before_midnight(self):
        import app
        rows = [
            {"awb": "EVE", "am_time": datetime(2026, 11, 29, 22, 0)},
            {"awb": "DAY", "am_time": datetime(2026, 11, 29, 15, 0)},
            {"awb": "NIGHT", "am_time": datetime(2026, 11, 30, 1, 0)},
        ]
        with mock.patch.object(app.storage_manager, "get_snapshot_rows", return_value=rows):
            got = app._shift_snapshot_rows(set(), now=datetime(2026, 11, 30, 2, 0))
        self.assertEqual([r["awb"] for r in got], ["EVE", "NIGHT"])

    def test_store_button_carries_requested_state(self):
        import app
        source = Path(app.__file__).read_text(encoding="utf-8")
        self.assertIn('"want": "store"', source)
        self.assertIn('"want": "unstore"', source)
        self.assertIn('Input({"type": "store-btn", "index": ALL, "want": ALL}, "n_clicks")', source)
