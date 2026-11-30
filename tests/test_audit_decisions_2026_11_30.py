"""Regression tests for the owner-decided audit items F09, F10, F12, F14 (2026-11-30).

F11 (aged-tier order) lives in tests/test_priority_engine.py.
"""
import json
import os
import re
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import pandas as pd

import data_reader
import storage_manager

ROOT = Path(__file__).resolve().parents[1]


class _SharedDirCase(unittest.TestCase):
    def setUp(self):
        self._old_shared = os.environ.get("FLOW_SHARED_STATE_DIR")
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        os.environ["FLOW_SHARED_STATE_DIR"] = str(self.dir)
        storage_manager._last_good["data"] = {}
        storage_manager._invalidate_read_cache()

    def tearDown(self):
        storage_manager._invalidate_read_cache()
        if self._old_shared is None:
            os.environ.pop("FLOW_SHARED_STATE_DIR", None)
        else:
            os.environ["FLOW_SHARED_STATE_DIR"] = self._old_shared
        self._tmp.cleanup()

    def _write_stored(self, entries: dict) -> Path:
        path = storage_manager.get_storage_path()
        path.write_text(json.dumps(entries), encoding="utf-8")
        return path


def _entry(days_ago: float, awb: str = "") -> dict:
    return {
        "stored_at": (datetime.now() - timedelta(days=days_ago)).isoformat(),
        "stored_by": "teszt",
        "stored_on": "teszt",
        "snapshot": {"awb": awb, "am_time": "2026-11-01T08:00:00"},
    }


class StoredRetentionTests(_SharedDirCase):
    """F09: 30-day retention for stored entries that left the live data."""

    def test_old_entry_not_in_live_data_is_removed(self):
        self._write_stored({
            "OLD_GONE": _entry(31),
            "OLD_LIVE": _entry(45),
            "NEW_GONE": _entry(5),
            "BAD_DATE": {"stored_at": "nem-datum", "snapshot": {}},
        })
        removed = storage_manager.cleanup_expired({"OLD_LIVE", "OTHER"})
        self.assertEqual(removed, 1)
        self.assertEqual(set(storage_manager.load_stored()), {"OLD_LIVE", "NEW_GONE", "BAD_DATE"})

    def test_empty_live_set_never_cleans(self):
        path = self._write_stored({"OLD_GONE": _entry(90)})
        before = path.read_text(encoding="utf-8")
        self.assertEqual(storage_manager.cleanup_expired(set()), 0)
        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_unreadable_file_is_never_written(self):
        self._write_stored({"OLD_GONE": _entry(90)})
        self.assertEqual(storage_manager.get_stored_awbs(), {"OLD_GONE"})  # last good copy
        path = storage_manager.get_storage_path()
        path.write_text("{ felig irt", encoding="utf-8")
        with self.assertRaises(storage_manager.SharedStateReadError):
            storage_manager.cleanup_expired({"X"})
        self.assertEqual(path.read_text(encoding="utf-8"), "{ felig irt")
        self.assertFalse(storage_manager._lock_path().exists())

    def test_nothing_expired_does_not_touch_the_file(self):
        path = self._write_stored({"NEW_GONE": _entry(1)})
        mtime = path.stat().st_mtime_ns
        self.assertEqual(storage_manager.cleanup_expired({"X"}), 0)
        self.assertEqual(path.stat().st_mtime_ns, mtime)


class StoredReadCacheTests(_SharedDirCase):
    """F09: get_stored_awbs / get_snapshot_rows are mtime-cached."""

    def test_unchanged_file_is_read_once(self):
        self._write_stored({"A1": _entry(1, "A1"), "B2": _entry(1, "B2")})
        real = storage_manager.read_shared_json
        with mock.patch.object(storage_manager, "read_shared_json", side_effect=real) as reader:
            for _ in range(5):
                storage_manager.get_stored_awbs()
                storage_manager.get_snapshot_rows({"B2"})
        self.assertEqual(reader.call_count, 1)

    def test_own_write_invalidates_cache(self):
        self._write_stored({"A1": _entry(1, "A1")})
        self.assertEqual(storage_manager.get_stored_awbs(), {"A1"})
        storage_manager.set_stored("B2", True, {"awb": "B2"})
        self.assertEqual(storage_manager.get_stored_awbs(), {"A1", "B2"})

    def test_external_change_is_picked_up(self):
        path = self._write_stored({"A1": _entry(1, "A1")})
        self.assertEqual(storage_manager.get_stored_awbs(), {"A1"})
        path.write_text(json.dumps({"A1": _entry(1, "A1"), "C3": _entry(1, "C3")}), encoding="utf-8")
        st = path.stat()
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))
        self.assertEqual(storage_manager.get_stored_awbs(), {"A1", "C3"})

    def test_snapshot_rows_are_copies(self):
        self._write_stored({"A1": _entry(1, "A1")})
        rows = storage_manager.get_snapshot_rows(set())
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["is_stored"])
        self.assertIsInstance(rows[0]["am_time"], datetime)
        rows[0]["mutated"] = True
        self.assertNotIn("mutated", storage_manager.get_snapshot_rows(set())[0])
        self.assertEqual(storage_manager.get_snapshot_rows({"A1"}), [])


class GlabsShippableSourceTests(unittest.TestCase):
    """F10: counter == green dropdown rows (E_COMM N column), stored overlay included."""

    @staticmethod
    def _pallets() -> pd.DataFrame:
        base = {
            "glabs_id": "G1", "plate": "TESZT-001", "driver_checkin": None,
            "rest_until": None, "rest_declared": False, "issued_time": None,
        }
        rows = [
            # BUD H says ready, E_COMM N says not ready -> must NOT count.
            {**base, "awb": "111-00000001", "bud_lmp": "L1", "kiad_status": "Kiadható"},
            # BUD H not ready, E_COMM N ready -> must count.
            {**base, "awb": "111-00000002", "bud_lmp": "L1", "kiad_status": "Felvéve"},
            # BUD H ready, E_COMM N not ready -> must NOT count.
            {**base, "awb": "111-00000003", "bud_lmp": "L2", "kiad_status": "Kiadható"},
            # Issued row is dropped from the GLABS totals.
            {**base, "awb": "111-00000004", "bud_lmp": "L2", "kiad_status": "Kiadva"},
        ]
        return pd.DataFrame(rows)

    def test_counter_matches_dropdown_ready_rows(self):
        now = datetime.now()
        ecomm = pd.DataFrame([{
            "awb": "111-00000001", "lmp": "L1", "status": "Felvéve",
            "am_time": now - timedelta(hours=1), "is_shippable": False,
        }])
        kpi = {"awb_status_map": {
            "111-00000001": "Felvéve",
            "111-00000002": "Kiadható",
            "111-00000003": "Megérkezett",
            "111-00000004": "Kiadható",
        }}
        with mock.patch.object(data_reader, "_read_ecomm", return_value=(ecomm, set(), kpi, [])):
            df, errors, _kpi, _uld = data_reader.load_data(pallets=self._pallets())

        self.assertEqual(errors, {})
        row = df.iloc[0]
        items = row["glabs_loading_items"]
        self.assertEqual(row["glabs_total"], 3)
        self.assertEqual(row["glabs_shippable"], sum(1 for i in items if i["is_ready"]))
        self.assertEqual(row["glabs_shippable"], 1)
        self.assertAlmostEqual(row["glabs_ratio"], 1 / 3)

    def _df(self, stale_base: int = 99) -> pd.DataFrame:
        items = [
            {"lmp": "L1", "awb": "A", "status": "Kiadható", "is_ready": True},
            {"lmp": "L1", "awb": "B", "status": "Felvéve", "is_ready": False},
            {"lmp": "L2", "awb": "C", "status": "Felvéve", "is_ready": False},
        ]
        rows = []
        for awb in ("A", "B"):
            rows.append({
                "awb": awb, "lmp": "L1", "bud_lmp": "L1", "glabs_id": "G1", "glabs_total": 3,
                # Old (BUD-based) cache value: must be recomputed from the items.
                "glabs_shippable": stale_base, "glabs_shippable_base": stale_base,
                "glabs_ratio": 1.0, "glabs_ratio_base": 1.0,
                "glabs_loading_items": [dict(i) for i in items],
                "glabs_loading_items_base": [dict(i) for i in items],
                "glabs_ready_items": [dict(i) for i in items],
                "glabs_ready_items_base": [dict(i) for i in items],
                "bud_is_shippable": awb == "B", "is_shippable": False,
            })
        return pd.DataFrame(rows)

    def _apply(self, stored: set) -> pd.DataFrame:
        import data_cache
        return data_cache._apply_stored_state(self._df(), stored)

    @staticmethod
    def _ready(items) -> int:
        return sum(1 for i in items if i.get("is_ready"))

    def test_overlay_counter_equals_ready_rows_without_stored(self):
        out = self._apply(set())
        for _, row in out.iterrows():
            self.assertEqual(row["glabs_shippable"], 1)
            self.assertEqual(row["glabs_shippable"], self._ready(row["glabs_loading_items"]))

    def test_stored_not_ready_item_turns_green_and_counts_once(self):
        out = self._apply({"B"})
        for _, row in out.iterrows():
            items = row["glabs_loading_items"]
            self.assertEqual(row["glabs_shippable"], 2)
            self.assertEqual(row["glabs_shippable"], self._ready(items))
            b = [i for i in items if i["awb"] == "B"][0]
            self.assertTrue(b["is_ready"] and b["is_manual"])
            self.assertEqual(b["status"], "Betárolva")
            self.assertEqual(len(items), 3)
            self.assertAlmostEqual(row["glabs_ratio"], 2 / 3)

    def test_stored_already_ready_item_is_not_double_counted(self):
        out = self._apply({"A"})
        for _, row in out.iterrows():
            self.assertEqual(row["glabs_shippable"], 1)
            self.assertEqual(self._ready(row["glabs_loading_items"]), 1)


class StaleEcommLabelTests(unittest.TestCase):
    """F12: stale E_COMM is reported as save age, not as an unreadable source."""

    def setUp(self):
        import data_cache
        self.dc = data_cache
        with data_cache._lock:
            self.saved_state = dict(data_cache._state)

    def tearDown(self):
        with self.dc._lock:
            self.dc._state.clear()
            self.dc._state.update(self.saved_state)

    def test_label_format(self):
        self.assertEqual(data_reader.ecomm_stale_label(75.4), "E_COMM utolsó mentés: 75 perce")
        self.assertEqual(data_reader.ecomm_stale_label(5 * 60 + 10), "E_COMM utolsó mentés: 5 órája")
        self.assertEqual(data_reader.ecomm_stale_label(3 * 24 * 60), "E_COMM utolsó mentés: 3 napja")
        self.assertEqual(data_reader.ecomm_stale_label(None), "E_COMM utolsó mentés: 0 perce")

    def test_cold_start_stale_is_not_unreadable(self):
        dc = self.dc
        with dc._lock:
            dc._state["df"] = None
            dc._state["outbound_cards"] = []
            dc._state["uld_data"] = []
            dc._state["errors"] = {}
            dc._state["read_stall_since"] = None
        result = (
            pd.DataFrame(),
            {"error": "Az E_COMM fájl túl régi", "hard_read_failure": True,
             "ecomm_source_stale": True, "ecomm_source_age_minutes": 83.0},
            {}, [], {}, set(), [],
        )
        with mock.patch.object(dc, "_has_good_data_locked", return_value=False):
            self.assertFalse(dc._apply_read_result(result, first=True))
        state = dc.get_state()
        self.assertEqual(state["status"], "error")
        self.assertEqual(state["errors"]["error"], "E_COMM utolsó mentés: 83 perce")
        self.assertTrue(state["errors"]["ecomm_source_stale"])
        self.assertNotIn("nem olvasható", state["errors"]["error"])
        self.assertEqual(state["read_stall_reason"], "E_COMM utolsó mentés: 83 perce")

    def test_real_read_error_keeps_unreadable_text(self):
        dc = self.dc
        result = (pd.DataFrame(), {"error": "zárolva", "hard_read_failure": True},
                  {}, [], {}, set(), [])
        with mock.patch.object(dc, "_has_good_data_locked", return_value=False):
            dc._apply_read_result(result, first=True)
        self.assertIn("nem olvasható", dc.get_state()["errors"]["error"])

    def test_threshold_comes_from_config(self):
        import config
        self.assertEqual(config._DEFAULT["ecomm_stale_after_minutes"], 60)
        self.assertEqual(config._positive_minutes("90", 60), 90)
        self.assertEqual(config._positive_minutes(0, 60), 60)
        self.assertEqual(config._positive_minutes("x", 60), 60)
        self.assertIs(data_reader.ECOMM_STALE_AFTER_MINUTES, config.ECOMM_STALE_AFTER_MINUTES)


class KpiHungarianLabelTests(unittest.TestCase):
    """F14: the KPI page speaks Hungarian (abbreviations like ATA/NOA/AWB stay)."""

    ENGLISH = (
        "Shift based", "Day based", "Previous", "Warehouse tracking", "Next 12 hours",
        "No data yet", "Closed hour", "Flagged records", "Inbound avg/day", "Period total",
        "Daily average", "Average stage durations", "Operational time bands",
        "Expected arrivals", "Already arrived", "Unit ratios", "Select operational day",
        "Next day", "Today",
    )

    def _layout_text(self) -> str:
        import app
        return json.dumps(app._kpi_page_layout().to_plotly_json(), default=str, ensure_ascii=False)

    def test_layout_has_no_english_labels(self):
        text = self._layout_text()
        for phrase in self.ENGLISH:
            self.assertNotIn(phrase, text, phrase)
        for phrase in ("Műszak", "Előző", "Raktárkövetés", "Előző nap", "Következő nap"):
            self.assertIn(phrase, text)

    def test_kpi_js_visible_strings_are_hungarian(self):
        sources = {
            name: (ROOT / "assets" / name).read_text(encoding="utf-8")
            for name in ("kpi_page.js", "kpi_bands.js", "kpi_temu.js", "kpi_trend.js", "kpi_snap.js")
        }
        checks = {
            "kpi_page.js": ("\"No data yet\"", "\"Closed hour\"", ">Next 12 hours<"),
            "kpi_bands.js": ("<b>Today</b>", ">Previous</b>", "\"Day\" : \"Night\""),
            "kpi_temu.js": (">Flagged records<", "Flagged XLSX", "All countries\", null"),
            "kpi_trend.js": ("placeholder=\"Search...\"", "No matches"),
            "kpi_snap.js": ("SHIFT VOLUME", "TIME BANDS"),
        }
        for name, phrases in checks.items():
            for phrase in phrases:
                self.assertNotIn(phrase, sources[name], f"{name}: {phrase}")
        self.assertIn("Még nincs adat", sources["kpi_page.js"])
        self.assertIn("Lezárt óra", sources["kpi_page.js"])
        self.assertIn("Kiszűrt rekordok", sources["kpi_temu.js"])
        self.assertTrue(re.search(r"Nappal|Éjszaka", sources["kpi_bands.js"]))


if __name__ == "__main__":
    unittest.main()
