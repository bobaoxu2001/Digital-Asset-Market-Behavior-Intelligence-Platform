"""Run the dashboard against bundled data without a server or external APIs."""
import os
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


def run_page(page: Path):
    # AppTest initializes widget state on the caller thread. Use its local
    # runner directly so all Streamlit calls have a script context.
    runner = LocalScriptRunner(
        str(page),
        SafeSessionState(SessionState(), lambda: None),
        PagesManager(str(page), ScriptCache(), setup_watcher=False),
    )
    return runner.run(timeout=60)


def check_page(page: Path) -> None:
    tree = run_page(page)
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
    if page.name == "app.py":
        if len(tree.get("plotly_chart")) != 4 or len(tree.metric) != 7:
            raise RuntimeError("Expected four charts and seven snapshot metrics on the home page")
        if not any("Bundled sample as of" in text.value for text in tree.caption):
            raise RuntimeError("Missing data date")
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
    with app_test.TMP_DIR as tmp, patch.dict(os.environ, {"DASHBOARD_USE_SAMPLE": "0"}):
        processed = Path(tmp) / "processed"
        with patch.object(config, "PROCESSED_DIR", processed):
            for page in [home, *pages]:
                check_page(page)
            if processed.exists():
                raise RuntimeError("A dashboard render wrote into the pipeline directory")

            # An interrupted legacy bootstrap must not poison the shared cache.
            processed.mkdir()
            (processed / ".sample_mode").touch()
            check_page(home)
            print("[ok] recovery from an interrupted sample copy")

            # An unreadable local snapshot must stay distinct from bundled data.
            (processed / ".sample_mode").unlink()
            features = processed / "features.parquet"
            features.write_bytes(b"incomplete")
            failed = run_page(home)
            if failed.exception or len(failed.error) != 1 or failed.sidebar.info:
                raise RuntimeError("Expected a controlled local data error without sample fallback")
            if not any(button.label == "Retry loading data" for button in failed.button):
                raise RuntimeError("Expected a retry control")
            features.write_bytes((config.SAMPLE_DIR / "features_sample.parquet").read_bytes())
            recovered = run_page(home)
            if recovered.exception or recovered.error or len(recovered.get("plotly_chart")) != 4:
                raise RuntimeError("Corrected local data was not picked up on retry")
            print("[ok] recovery after a failed snapshot read")


if __name__ == "__main__":
    main()
