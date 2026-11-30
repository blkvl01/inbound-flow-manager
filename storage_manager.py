"""
Shared "Betarolva" state for multi-user use.

stored_awbs.shared.json format:
  {
    "<awb>": {
      "stored_at": "<ISO datetime>",
      "stored_by": "<DOMAIN\\user or username>",
      "stored_on": "<computer>",
      "snapshot": { ...row dict... }
    }
  }

The file is stored in a shared writable folder. The frozen one-file release
automatically uses the discovered OneDrive workspace; a launcher may override
this with FLOW_SHARED_STATE_DIR.
"""
import json
import logging
import os
import socket
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)

_LOCK_TIMEOUT_S = 15.0
_LOCK_POLL_S = 0.20
_LOCK_STALE_S = 120.0


def _shared_base_dir() -> Path:
    # Launcher sets FLOW_SHARED_STATE_DIR to the SharePoint folder so the
    # shared JSON lives there even when the exe runs from a local TEMP copy.
    env_override = os.environ.get("FLOW_SHARED_STATE_DIR", "").strip()
    if env_override:
        shared_dir = Path(env_override)
        if shared_dir.is_dir():
            return shared_dir
        log.warning("FLOW_SHARED_STATE_DIR unavailable (%s), falling back to exe folder", shared_dir)

    # Keep the multi-user state in the canonical discovered OneDrive workspace
    # automatically when the frozen EXE is used. The saved picker value is
    # cleared by config startup once this canonical path is available.
    try:
        from config import _find_shared_state_folder, read_config_snapshot

        shared_state_folder = _find_shared_state_folder()
        if shared_state_folder:
            return Path(shared_state_folder)

        configured = str(read_config_snapshot().get("shared_state_dir") or "").strip()
        if configured:
            shared_dir = Path(configured)
            if shared_dir.is_dir():
                return shared_dir
            log.warning("Configured shared-state directory unavailable (%s), using local fallback", shared_dir)
    except (OSError, ImportError, ValueError, TypeError) as exc:
        log.warning("Shared-state discovery failed: %s", exc)

    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent

    # No project-owned fallback directory is created. The executable/source
    # directory already exists and the shared files are written directly there.
    return base


def _path() -> Path:
    return _shared_base_dir() / "stored_awbs.shared.json"


def _lock_path() -> Path:
    return _shared_base_dir() / "stored_awbs.shared.lock"


def get_storage_path() -> Path:
    return _path()


def get_storage_mtime() -> float:
    try:
        return _path().stat().st_mtime
    except OSError:
        return 0.0


class SharedStateReadError(RuntimeError):
    """A shared JSON file exists but cannot be read right now.

    OneDrive sync, a lock held by another process or a half-written file all
    end up here. Writers must not treat this as an empty state: writing back
    would wipe every other user's entries.
    """


# Last successfully read content; a transient read error falls back to it on
# the read-only path instead of showing an empty "nothing stored" state.
_last_good: dict = {"data": {}}


def read_shared_json(path: Path, label: str, *, strict: bool):
    """Read a shared JSON dict. Missing file -> {}; unreadable -> error.

    strict=True raises SharedStateReadError (write paths), strict=False
    returns None so the caller can keep its last good copy (read paths).
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except Exception as exc:
        log.error("%s shared read error: %s", label, exc)
        if strict:
            raise SharedStateReadError(f"{label}: {exc}") from exc
        return None
    if not isinstance(data, dict):
        log.error("%s shared file is not a dict: %s", label, path)
        if strict:
            raise SharedStateReadError(f"{label}: not a JSON object")
        return None
    return data


# mtime-keyed read cache (notes_manager pattern): a UI render must not re-read
# and re-parse the shared OneDrive file when it has not changed.
_read_cache: dict = {"key": None, "data": {}, "rows": None}


def _file_key(path: Path):
    try:
        st = path.stat()
    except OSError:
        return None
    return (str(path), st.st_mtime_ns, st.st_size)


def _invalidate_read_cache() -> None:
    _read_cache.update({"key": None, "data": {}, "rows": None})


def _read_unlocked(strict: bool = False) -> dict:
    data = read_shared_json(_path(), "stored_awbs", strict=strict)
    if data is None:
        return dict(_last_good["data"])
    _last_good["data"] = data
    return data


def load_stored() -> dict:
    """Shared stored state. mtime-cached; a transient read error is never cached."""
    path = _path()
    key = _file_key(path)
    if key is not None and _read_cache["key"] == key:
        return dict(_read_cache["data"])
    data = read_shared_json(path, "stored_awbs", strict=False)
    if data is None:
        return dict(_last_good["data"])
    _last_good["data"] = data
    _read_cache.update({"key": key, "data": data, "rows": None})
    return dict(data)


def _atomic_write(data: dict):
    target = _path()
    target.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(
        prefix=target.stem + ".",
        suffix=".tmp",
        dir=str(target.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
            f.flush()
        try:
            os.replace(tmp_name, target)
        except OSError:
            with open(target, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)
                f.flush()
    finally:
        try:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        except OSError:
            pass


def _acquire_lock(timeout_s: float = _LOCK_TIMEOUT_S):
    lock = _lock_path()
    deadline = time.time() + timeout_s

    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        {
                            "created_at": datetime.now().isoformat(),
                            "user": os.environ.get("USERNAME", "unknown"),
                            "host": socket.gethostname(),
                            "pid": os.getpid(),
                        },
                        ensure_ascii=False,
                    )
                )
            return
        except FileExistsError:
            try:
                age = time.time() - lock.stat().st_mtime
                if age > _LOCK_STALE_S:
                    log.warning("Removing stale shared lock: %s", lock)
                    lock.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue

            if time.time() >= deadline:
                raise TimeoutError(f"Shared storage lock timeout: {lock}")
            time.sleep(_LOCK_POLL_S)


def _release_lock():
    try:
        _lock_path().unlink(missing_ok=True)
    except OSError as exc:
        log.warning("Shared storage lock release error: %s", exc)


@contextmanager
def _locked_data():
    _acquire_lock()
    try:
        # strict: an unreadable file must abort the write, never be replaced by {}.
        data = _read_unlocked(strict=True)
        yield data
        _atomic_write(data)
        _invalidate_read_cache()
    finally:
        _release_lock()


def _to_snapshot(row: dict) -> dict:
    """Convert a df row dict to a JSON-serialisable snapshot."""
    snap = {}
    for k, v in row.items():
        if isinstance(v, datetime):
            snap[k] = v.isoformat()
        elif v is None or isinstance(v, (str, int, float, bool)):
            snap[k] = v
        else:
            try:
                json.dumps(v)
                snap[k] = v
            except (TypeError, ValueError):
                snap[k] = str(v)
    return snap


def _from_snapshot(snap: dict) -> dict:
    """Restore datetime fields from ISO strings in a snapshot."""
    date_fields = ("am_time", "ar_time", "driver_checkin", "rest_until")
    row = dict(snap)
    for field in date_fields:
        v = row.get(field)
        if isinstance(v, str):
            try:
                row[field] = datetime.fromisoformat(v)
            except ValueError:
                row[field] = None
    return row


def get_stored_awbs() -> set:
    return set(load_stored().keys())


def is_stored(awb: str) -> bool:
    return awb in load_stored()


def mark_stored(awb: str, row: dict):
    with _locked_data() as data:
        data[awb] = {
            "stored_at": datetime.now().isoformat(),
            "stored_by": os.environ.get("USERNAME", "unknown"),
            "stored_on": socket.gethostname(),
            "snapshot": _to_snapshot(row),
        }
    log.info("Betarolva: %s", awb)


def mark_many_stored(rows_by_awb: dict[str, dict]) -> tuple[int, set]:
    """Store multiple AWBs in one locked shared-state write.

    Returns (newly_stored_count, all_stored_awbs_after_write).
    """
    now = datetime.now().isoformat()
    user = os.environ.get("USERNAME", "unknown")
    host = socket.gethostname()
    stored_count = 0
    with _locked_data() as data:
        for awb, row in (rows_by_awb or {}).items():
            awb_text = str(awb or "").strip()
            if not awb_text or awb_text in data:
                continue
            data[awb_text] = {
                "stored_at": now,
                "stored_by": user,
                "stored_on": host,
                "snapshot": _to_snapshot(row or {}),
            }
            stored_count += 1
        stored_awbs = set(data.keys())
    if stored_count:
        log.info("Betarolva kamionrol: %s tetel", stored_count)
    return stored_count, stored_awbs


def mark_unstored(awb: str):
    removed = False
    with _locked_data() as data:
        if awb in data:
            del data[awb]
            removed = True
    if removed:
        log.info("Visszarakva: %s", awb)


def toggle_stored(awb: str, row: dict) -> tuple[bool, set]:
    """Toggle one AWB in a single locked read/write cycle.

    Returns (is_now_stored, all_stored_awbs_after_write).
    """
    with _locked_data() as data:
        if awb in data:
            del data[awb]
            is_now_stored = False
            log.info("Visszarakva: %s", awb)
        else:
            data[awb] = {
                "stored_at": datetime.now().isoformat(),
                "stored_by": os.environ.get("USERNAME", "unknown"),
                "stored_on": socket.gethostname(),
                "snapshot": _to_snapshot(row),
            }
            is_now_stored = True
            log.info("Betarolva: %s", awb)
        return is_now_stored, set(data.keys())


def set_stored(awb: str, want_stored: bool, row: dict | None = None) -> tuple[bool, bool, set]:
    """Idempotently set one AWB's stored state to what the user saw and asked.

    A click from a stale view (another user already changed it) or a repeated
    click is a no-op instead of flipping the state back.
    Returns (changed, is_now_stored, all_stored_awbs_after_call).
    """
    changed = False
    with _locked_data() as data:
        if want_stored and awb not in data:
            data[awb] = {
                "stored_at": datetime.now().isoformat(),
                "stored_by": os.environ.get("USERNAME", "unknown"),
                "stored_on": socket.gethostname(),
                "snapshot": _to_snapshot(row or {}),
            }
            changed = True
            log.info("Betarolva: %s", awb)
        elif not want_stored and awb in data:
            del data[awb]
            changed = True
            log.info("Visszarakva: %s", awb)
        return changed, awb in data, set(data.keys())


def _parsed_snapshot_rows() -> list[tuple[str, dict]]:
    stored = load_stored()
    key = _read_cache["key"]
    if key is not None and _read_cache["rows"] is not None:
        return _read_cache["rows"]
    rows: list[tuple[str, dict]] = []
    for awb, entry in stored.items():
        if not isinstance(entry, dict):
            continue
        snap = entry.get("snapshot", {})
        if snap:
            row = _from_snapshot(snap)
            row["is_stored"] = True
            row["_snapshot"] = True
            row["stored_at"] = entry.get("stored_at", "")
            row["stored_by"] = entry.get("stored_by", "")
            row["stored_on"] = entry.get("stored_on", "")
            rows.append((awb, row))
    if key is not None and _read_cache["key"] == key:
        _read_cache["rows"] = rows
    return rows


def get_snapshot_rows(exclude_awbs: set) -> list[dict]:
    """Return snapshot dicts for stored AWBs NOT in the live dataset."""
    exclude = exclude_awbs or set()
    return [dict(row) for awb, row in _parsed_snapshot_rows() if awb not in exclude]


# F09: time-based retention. A stored entry whose AWB is gone from the live
# data and was stored more than this many days ago is removed on the
# background refresh (the "Kiadva" cleanup alone never catches items that
# never reach BUD-Pallets or were deleted there).
STORED_RETENTION_DAYS = 30


def _stored_age_days(entry, now: datetime) -> float | None:
    if not isinstance(entry, dict):
        return None
    try:
        stored_at = datetime.fromisoformat(str(entry.get("stored_at") or ""))
    except ValueError:
        return None
    if stored_at.tzinfo is not None:
        stored_at = stored_at.replace(tzinfo=None)
    return (now - stored_at).total_seconds() / 86400.0


def cleanup_expired(live_awbs: set, max_age_days: float = STORED_RETENTION_DAYS) -> int:
    """Drop stored entries older than max_age_days whose AWB is not live.

    Called only from the background refresh. An empty live set is skipped (it
    can be a transient empty read). An entry with an unparseable stored_at is
    kept. An unreadable shared file raises SharedStateReadError inside the
    lock before anything is written.
    """
    live = {str(a).strip() for a in (live_awbs or set()) if str(a).strip()}
    if not live:
        return 0
    now = datetime.now()

    def _expired(awb, entry) -> bool:
        if awb in live:
            return False
        age = _stored_age_days(entry, now)
        return age is not None and age > max_age_days

    if not any(_expired(awb, entry) for awb, entry in load_stored().items()):
        return 0
    removed = 0
    with _locked_data() as data:
        for awb in [a for a, e in data.items() if _expired(a, e)]:
            del data[awb]
            removed += 1
    if removed:
        log.info("Betarolva cleanup: %d lejart bejegyzes (> %s nap, nincs a live adatban)",
                 removed, max_age_days)
    return removed
