"""T151: the optional compiled part of the plain engine, `native`: the module _fast when it was built (tools/build_fast_engine.py) and
GOAL2_ENGINE_PYTHON is not set, else None. The Python classes are the reference; both give the same results."""
import os

native = None
if not os.environ.get("GOAL2_ENGINE_PYTHON"):
    try:
        from . import _fast as native
    except ImportError:
        pass
