"""X7 test hygiene: imported first by every test module.

Points every default data path at a per-run temp dir so a test run never writes to
hark-open/data/*.sqlite or hark-open/workspace/. setdefault is NOT used for these:
a developer's shell MEMORY_DB must not leak real data into tests either.
"""
import atexit
import os
import shutil
import tempfile

if not os.environ.get("HARK_TEST_ISOLATED"):
    TMP = tempfile.mkdtemp(prefix="hark-tests-")
    os.environ["HARK_TEST_ISOLATED"] = TMP
    os.environ["MEMORY_DB"] = os.path.join(TMP, "memory.sqlite")
    os.environ["PROJECTS_DB"] = os.path.join(TMP, "projects.sqlite")
    os.environ["SCHEDULER_DB"] = os.path.join(TMP, "scheduler.sqlite")
    os.environ["HARK_WORKSPACE"] = os.path.join(TMP, "workspace")
    os.environ["INTELLIGENCE_DB"] = os.path.join(TMP, "intelligence.sqlite")
    os.environ.pop("LLM_FALLBACK", None)
    atexit.register(shutil.rmtree, TMP, True)
TMP = os.environ["HARK_TEST_ISOLATED"]
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
