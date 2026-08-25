"""Varredura visual e funcional não destrutiva do Streamlit com Playwright."""

import json
import re
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs/visual_qa"
SCREENSHOTS = OUTPUT / "screenshots"
BASE_URL = "http://127.0.0.1:8765"
VIEWPORTS = {
    "1366x768": {"width": 1366, "height": 768},
    "1920x1080": {"width": 1920, "height": 1080},
}
REGISTRY = json.loads((ROOT / "config/page_registry.json").read_text(encoding="utf-8"))
REGISTERED_PAGES = [
    {**page, "group": group["name"], "menu": group["menu"]}
    for group in REGISTRY["groups"]
    for page in group["pages"]
]


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-") or "page"


def settle(page) -> None:
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(2500)


def inspect(page, *, viewport: str, mode: str, label: str, elapsed_ms: float) -> dict:
    body = page.locator("body").inner_text()
    exceptions = page.locator('[data-testid="stException"]').all_inner_texts()
    visible_errors = page.locator('[data-testid="stAlert"]').all_inner_texts()
    geometry = page.evaluate(
        """() => ({
          innerWidth: window.innerWidth,
          scrollWidth: document.documentElement.scrollWidth,
          innerHeight: window.innerHeight,
          scrollHeight: document.documentElement.scrollHeight
        })"""
    )
    image = SCREENSHOTS / f"{viewport}__{mode}__{slug(label)}.png"
    page.screenshot(path=str(image), full_page=True)
    return {
        "viewport": viewport,
        "mode": mode,
        "page": label,
        "elapsed_ms": round(elapsed_ms, 2),
        "url": page.url,
        "title": page.title(),
        "exceptions": exceptions,
        "alerts": visible_errors,
        "horizontal_overflow_px": max(0, geometry["scrollWidth"] - geometry["innerWidth"]),
        "document_height_px": geometry["scrollHeight"],
        "has_traceback": "Traceback (most recent call last)" in body,
        "has_real_banner": "DADOS PÚBLICOS REAIS" in body,
        "has_demo_banner": "DEMONSTRAÇÃO" in body,
        "view_more_visible": "View more" in body,
        "screenshot": str(image.relative_to(ROOT)),
        "body_excerpt": body[:700],
    }


def main() -> None:
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "base_url": BASE_URL,
        "registered_pages": REGISTERED_PAGES,
        "registered_page_count": len(REGISTERED_PAGES),
        "expected_combinations": len(REGISTERED_PAGES) * len(VIEWPORTS) * 2,
        "results": [],
        "runtime_errors": [],
    }
    with sync_playwright() as engine:
        browser = engine.chromium.launch(headless=True)
        for viewport_name, viewport in VIEWPORTS.items():
            context = browser.new_context(viewport=viewport)
            page = context.new_page()
            page.on("pageerror", lambda error: report["runtime_errors"].append(str(error)))
            page.goto(BASE_URL, wait_until="domcontentloaded", timeout=30_000)
            settle(page)
            if "--demo-only" not in sys.argv:
                for item in REGISTERED_PAGES:
                    label, route = item["title"], item["route"]
                    started = time.perf_counter()
                    page.goto(BASE_URL + route, wait_until="domcontentloaded", timeout=30_000)
                    settle(page)
                    report["results"].append(
                        inspect(
                            page,
                            viewport=viewport_name,
                            mode="real",
                            label=label,
                            elapsed_ms=(time.perf_counter() - started) * 1000,
                        )
                    )
            page.goto(BASE_URL, wait_until="domcontentloaded", timeout=30_000)
            settle(page)
            environment_options = page.locator('[role="radio"]')
            if environment_options.count() == 2:
                switch_started = time.perf_counter()
                environment_options.nth(1).click(force=True, no_wait_after=True, timeout=5_000)
                page.wait_for_timeout(2500)
                report.setdefault("environment_switch_ms", []).append(
                    round((time.perf_counter() - switch_started) * 1000, 2)
                )
                report.setdefault("demo_switch", []).append(
                    "Dados sintéticos identificados" in page.locator("body").inner_text()
                )
                for item in REGISTERED_PAGES:
                    label, route = item["title"], item["route"]
                    started = time.perf_counter()
                    if route != "/":
                        link = page.locator('[data-testid="stSidebar"] a').filter(has_text=label)
                        if link.count() != 1:
                            report["runtime_errors"].append(
                                f"Rota não encontrada no menu: {label} ({route})"
                            )
                            continue
                        link.click(force=True, no_wait_after=True)
                        settle(page)
                    report["results"].append(
                        inspect(
                            page,
                            viewport=viewport_name,
                            mode="demo",
                            label=label,
                            elapsed_ms=(time.perf_counter() - started) * 1000,
                        )
                    )
            context.close()
        browser.close()
    (OUTPUT / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    page_timings = []
    for label in sorted({item["page"] for item in report["results"]}):
        samples = [item["elapsed_ms"] for item in report["results"] if item["page"] == label]
        page_timings.append(
            {
                "operation": label,
                "median_ms": round(statistics.median(samples), 2),
                "min_ms": min(samples),
                "max_ms": max(samples),
                "repetitions": len(samples),
            }
        )
    performance = {
        "measured_at": datetime.now(UTC).isoformat(),
        "environment": "Chromium Playwright na máquina local; não constitui SLA",
        "visual_measurements": page_timings,
        "environment_switch_ms": report.get("environment_switch_ms", []),
    }
    (ROOT / "data/metadata/performance_report.json").write_text(
        json.dumps(performance, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    failures = [item for item in report["results"] if item["exceptions"] or item["has_traceback"]]
    overflows = [item for item in report["results"] if item["horizontal_overflow_px"]]
    mixed = [
        item
        for item in report["results"]
        if (item["mode"] == "demo" and item["has_real_banner"])
        or (item["mode"] == "real" and item["has_demo_banner"])
    ]
    hidden = [item for item in report["results"] if item["view_more_visible"]]
    print(
        json.dumps(
            {
                "pages": len(report["results"]),
                "failures": failures,
                "overflows": overflows,
                "mixed_environments": mixed,
                "essential_pages_hidden": hidden,
                "runtime_errors": report["runtime_errors"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if failures or overflows or mixed or hidden or report["runtime_errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
