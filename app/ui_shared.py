"""Cache, caminhos e elementos compartilhados pelas páginas."""

from pathlib import Path

import pandas as pd
import streamlit as st

from fiscalizanatel.ui.operational import load_operational_case, load_operational_queue
from fiscalizanatel.ui.service import (
    assess_case_from_database,
    case_profile,
    database_counts,
    metrics,
    municipality_map_metrics,
    search_cases,
    source_snapshots,
    triage_queue,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE = PROJECT_ROOT / "data/fiscalizanatel.duckdb"
REVIEWS_DATABASE = PROJECT_ROOT / "data/fiscalizanatel_reviews.sqlite3"
DEMO_CASES = PROJECT_ROOT / "data/demo/cases.json"
PRIORITY_CONFIG = PROJECT_ROOT / "config/priority_rules.json"


def apply_visual_system() -> None:
    """Aplica a identidade institucional compartilhada sem alterar os dados."""
    st.html(
        """
        <style>
        :root { --fa-navy:#062454; --fa-blue:#1559c7; --fa-border:#dfe5ee; }
        [data-testid="stHeader"] { display:none; }
        [data-testid="stAppViewContainer"] { background:#f7f9fc; }
        [data-testid="stMain"] { padding-top:0; }
        [data-testid="stMainBlockContainer"] {
            padding:1.25rem 1.7rem 2.25rem; max-width:1800px;
        }
        [data-testid="stSidebar"] {
            border-right:1px solid var(--fa-border);
            box-shadow:1px 0 8px rgba(16,42,86,.04);
        }
        [data-testid="stSidebarContent"] { padding-top:.45rem; }
        [data-testid="stSidebarNav"] { padding-top:.25rem; }
        [data-testid="stSidebarNavLink"] {
            border-radius:7px; min-height:43px; margin:2px 9px; color:#18345f;
        }
        [data-testid="stSidebarNavLink"][aria-current="page"] {
            background:#edf3fc; color:#0d50b8; font-weight:650;
        }
        [data-testid="stSidebarNavLink"]:hover { background:#f3f6fb; }
        .fa-topbar {
            margin:-1.25rem -1.7rem 1.15rem; min-height:58px; padding:0 1.7rem;
            background:#062454; color:white;
            display:flex; align-items:center; justify-content:space-between;
            box-shadow:0 2px 8px rgba(6,36,84,.12);
        }
        .fa-topbar__brand { display:flex; align-items:center; gap:15px; }
        .fa-topbar__name { font-size:1.22rem; font-weight:760; letter-spacing:-.02em; }
        .fa-topbar__divider { width:1px; height:25px; background:rgba(255,255,255,.3); }
        .fa-topbar__tagline { font-size:.82rem; color:#e4ecf8; }
        .fa-topbar__actions { display:flex; gap:22px; font-size:.79rem; color:#eef4ff; }
        .fa-kicker {
            color:#1559c7; text-transform:uppercase; letter-spacing:.08em;
            font-size:.7rem; font-weight:750; margin-bottom:3px;
        }
        .fa-disclaimer {
            border-left:3px solid #8aa9dc; color:#667085; font-size:.76rem;
            padding-left:9px; margin:.25rem 0 .85rem;
        }
        h1 { font-size:1.62rem !important; letter-spacing:-.025em !important; }
        h2, h3 { letter-spacing:-.018em !important; }
        [data-testid="stMetric"] {
            background:#fff; border-color:var(--fa-border) !important;
            box-shadow:0 1px 3px rgba(16,42,86,.06);
        }
        [data-testid="stMetricLabel"] { color:#344054; }
        [data-testid="stMetricValue"] { color:#102a56; }
        [data-testid="stForm"], [data-testid="stVerticalBlockBorderWrapper"] {
            box-shadow:0 1px 4px rgba(16,42,86,.045);
        }
        [data-testid="stDataFrame"] { border-radius:7px; overflow:hidden; }
        .stButton > button[kind="primary"],
        .stFormSubmitButton > button[kind="primary"] {
            box-shadow:0 2px 5px rgba(21,89,199,.2);
        }
        @media (max-width:780px) {
            .fa-topbar__tagline,.fa-topbar__actions { display:none; }
            .fa-topbar { margin-left:-1rem; margin-right:-1rem; padding:0 1rem; }
            [data-testid="stMainBlockContainer"] { padding-left:1rem; padding-right:1rem; }
        }
        </style>
        """
    )


def institutional_header() -> None:
    st.html(
        """
        <div class="fa-topbar">
          <div class="fa-topbar__brand">
            <span class="fa-topbar__name">FiscalizAnatel</span>
            <span class="fa-topbar__divider"></span>
            <span class="fa-topbar__tagline">Inteligência regulatória para SCM</span>
          </div>
        </div>
        """
    )


def require_database() -> None:
    if not DATABASE.exists():
        st.error("Banco local não encontrado. Execute `python scripts/build_database.py`.")
        st.stop()


def database_revision() -> int:
    return DATABASE.stat().st_mtime_ns


@st.cache_data(ttl="5m", max_entries=10)
def cached_counts(database: str, revision: int) -> dict[str, int]:
    return database_counts(Path(database))


@st.cache_data(ttl="5m", max_entries=10)
def cached_sources(database: str, revision: int) -> pd.DataFrame:
    return source_snapshots(Path(database))


@st.cache_data(ttl="5m", max_entries=50)
def cached_search(database: str, revision: int, mode: str, query: str) -> pd.DataFrame:
    return search_cases(Path(database), mode, query)


@st.cache_data(ttl="5m", max_entries=50)
def cached_profile(database: str, revision: int, case_id: str) -> dict[str, pd.DataFrame]:
    return case_profile(Path(database), case_id)


@st.cache_data(ttl="5m", max_entries=50)
def cached_assessment(database: str, revision: int, case_id: str):  # noqa: ANN201
    return assess_case_from_database(Path(database), case_id)


@st.cache_data(ttl="5m", max_entries=10)
def cached_metrics(database: str, revision: int) -> dict[str, pd.DataFrame]:
    return metrics(Path(database))


@st.cache_data(ttl="1m", max_entries=10, refresh_mode="background")
def cached_map_metrics(database: str, revision: int) -> pd.DataFrame:
    return municipality_map_metrics(Path(database))


@st.cache_data(ttl="1m", max_entries=10, refresh_mode="background")
def cached_triage_queue(database: str, revision: int) -> pd.DataFrame:
    return triage_queue(Path(database))


@st.cache_data(ttl="1m", max_entries=10)
def cached_operational_queue(mode: str, database_revision_value: int) -> pd.DataFrame:
    return load_operational_queue(
        mode,
        database=DATABASE,
        reviews_database=REVIEWS_DATABASE,
        demo_path=DEMO_CASES,
        priority_config=PRIORITY_CONFIG,
    )


@st.cache_data(ttl="5m", max_entries=100)
def cached_operational_case(mode: str, case_id: str, database_revision_value: int):  # noqa: ANN201
    return load_operational_case(
        mode,
        case_id,
        database=DATABASE,
        demo_path=DEMO_CASES,
        priority_config=PRIORITY_CONFIG,
    )


def selected_case_id() -> str:
    case_id = st.session_state.get("selected_case_id")
    if not case_id:
        st.info("Selecione um caso na página Triagem para continuar.", icon=":material/search:")
        st.stop()
    return str(case_id)


def limitation_notice() -> None:
    st.info(
        "Triagem baseada em Anatel e IBGE. O sistema não emite decisão sancionatória. "
        "ASN não foi avaliado porque a reutilização da fonte técnica não está esclarecida.",
        icon=":material/info:",
    )
