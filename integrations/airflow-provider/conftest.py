"""Add provider root to sys.path so tests can import carbon_aware_operator directly."""
import sys
from pathlib import Path

_root = Path(__file__).parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

_sdk = _root.parent.parent / "sdk" / "python"
if str(_sdk) not in sys.path:
    sys.path.insert(0, str(_sdk))
