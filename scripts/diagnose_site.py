"""Diagnóstico não destrutivo orientado pelo inventário real de navegação."""

import json
import sys
import time
from pathlib import Path

import duckdb
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "app", ROOT / "src"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

REGISTRY = json.loads((ROOT / "config/page_registry.json").read_text(encoding="utf-8"))
REGISTERED = [
    {**page, "group": group["name"], "menu": group["menu"]}
    for group in REGISTRY["groups"]
    for page in group["pages"]
]


def real_case_id() -> str:
    with duckdb.connect(str(ROOT / "data/fiscalizanatel.duckdb"), read_only=True) as db:
        return str(db.execute("SELECT case_id FROM assessment LIMIT 1").fetchone()[0])


def main() -> None:
    results = []
    for mode in ("real", "demo"):
        for item in REGISTERED:
            page = ROOT / "app" / item["path"]
            started = time.perf_counter()
            app = AppTest.from_file(page, default_timeout=40)
            app.session_state["data_mode"] = mode
            app.session_state["selected_case_mode"] = mode
            app.session_state["selected_case_id"] = (
                real_case_id() if mode == "real" else "demo:A_coerente"
            )
            app.run()
            visible = " ".join(
                str(element.value)
                for group in (
                    app.title,
                    app.header,
                    app.subheader,
                    app.info,
                    app.warning,
                    app.error,
                )
                for element in group
            )
            results.append(
                {
                    "mode": mode,
                    "page": item["title"],
                    "path": item["path"],
                    "menu": item["menu"],
                    "group": item["group"],
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                    "exceptions": [str(element.value) for element in app.exception],
                    "errors": [str(element.value) for element in app.error],
                    "mojibake_visible": any(
                        token in visible for token in ("ÃƒÂ§", "ÃƒÂ£", "ÃƒÂ©", "Ã‚Â·")
                    ),
                }
            )
    registered_paths = {item["path"] for item in REGISTERED}
    discovered_paths = {
        str(path.relative_to(ROOT / "app")).replace("\\", "/")
        for path in (ROOT / "app/app_pages").glob("*.py")
    }
    payload = {
        "registered_page_count": len(REGISTERED),
        "menu_page_count": sum(bool(item["menu"]) for item in REGISTERED),
        "contextual_page_count": sum(not bool(item["menu"]) for item in REGISTERED),
        "unregistered_files": sorted(discovered_paths - registered_paths),
        "missing_files": sorted(registered_paths - discovered_paths),
        "results": results,
    }
    output = ROOT / "data/metadata/site_diagnostic.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    failed = [item for item in results if item["exceptions"]]
    summary = {**payload, "results": None, "failed": failed}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if failed or payload["missing_files"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
