"""Keep plain pytest runs away from the live shared OneDrive workspace."""
import atexit
import os
import shutil
import tempfile

if not os.environ.get("FLOW_SHARED_STATE_DIR"):
    _shared = tempfile.mkdtemp(prefix="flow-pytest-shared-")
    os.environ["FLOW_SHARED_STATE_DIR"] = _shared
    atexit.register(shutil.rmtree, _shared, ignore_errors=True)
