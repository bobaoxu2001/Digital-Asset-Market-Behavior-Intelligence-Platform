"""Run the dashboard against bundled data without a server or external APIs."""
from pathlib import Path
from unittest.mock import patch

from streamlit.runtime.memory_media_file_storage import MemoryMediaFileStorage
from streamlit.runtime.memory_uploaded_file_manager import MemoryUploadedFileManager
from streamlit.runtime.pages_manager import PagesManager
from streamlit.runtime.runtime import Runtime, RuntimeConfig
from streamlit.runtime.scriptrunner.script_cache import ScriptCache
from streamlit.runtime.state import SafeSessionState, SessionState
from streamlit.testing.v1 import app_test
from streamlit.testing.v1.local_script_runner import LocalScriptRunner

from src import config


def check_page(page: Path) -> None:
    # AppTest initializes widget state on the caller thread. Use its local
    # runner directly so all Streamlit calls have a script context.
    runner = LocalScriptRunner(
        str(page),
        SafeSessionState(SessionState(), lambda: None),
        PagesManager(str(page), ScriptCache(), setup_watcher=False),
    )
    tree = runner.run(timeout=60)
    for issue in [*tree.exception, *tree.error, *tree.warning]:
        raise RuntimeError(f"{page.name}: {issue.value}")
    if not any("bundled sample data" in item.value for item in tree.sidebar.info):
        raise RuntimeError(f"{page.name}: sample mode banner missing")

    # The sample may lack enough on-chain history to draw a meaningful chart.
    limited = page.name == "5_Onchain_Activity.py" and any(
        "On-chain activity is limited" in item.value for item in tree.main.info
    )
    if not tree.get("plotly_chart") and not limited:
        raise RuntimeError(f"{page.name}: expected a rendered chart")
    print(f"[ok] {page.name}")


def main() -> None:
    dashboard = config.ROOT / "dashboard"
    home = dashboard / "app.py"
    pages = sorted((dashboard / "pages").glob("*.py"))
    if len(pages) < 6:
        raise RuntimeError(f"Expected at least six dashboard pages, found {len(pages)}")

    Runtime(
        RuntimeConfig(
            script_path=str(home),
            media_file_storage=MemoryMediaFileStorage("/media"),
            uploaded_file_manager=MemoryUploadedFileManager("/upload"),
        )
    )
    # This standalone process owns AppTest's temporary workspace. Close it
    # explicitly so the sample copies never touch local pipeline outputs.
    with app_test.TMP_DIR as tmp, patch.object(config, "PROCESSED_DIR", Path(tmp) / "processed"):
        for page in [home, *pages]:
            check_page(page)


if __name__ == "__main__":
    main()
