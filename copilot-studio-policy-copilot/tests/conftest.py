"""Make the prototype importable from tests without packaging the module.

pytest loads conftest.py before collecting tests, so this puts the prototype
directory on sys.path first — letting test modules import policy_copilot at the
top of the file (no E402, no noqa needed).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "prototype"))
