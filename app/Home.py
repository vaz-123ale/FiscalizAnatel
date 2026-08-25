"""Entrada multipágina da Central de Inteligência Regulatória."""

import json
import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
for path in (PROJECT_ROOT, SRC):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from ui_shared import apply_visual_system, institutional_header  # noqa: E402

from fiscalizanatel.ui.selection import clear_context  # noqa: E402

st.set_page_config(page_title="FiscalizAnatel", page_icon=":material/policy:", layout="wide")
apply_visual_system()
institutional_header()
st.logo(PROJECT_ROOT / "app/assets/fiscalizanatel-mark.svg", size="medium")

st.session_state.setdefault("selected_case_id", None)
st.session_state.setdefault("selected_case_mode", "real")
st.session_state.setdefault("data_mode", "demo")
st.session_state.setdefault("selected_context", None)

with st.sidebar:
    label = st.segmented_control(
        "Ambiente",
        ["Dados reais", "Demonstração"],
        default="Dados reais" if st.session_state["data_mode"] == "real" else "Demonstração",
        key="global_mode_control",
    )
    new_mode = "real" if label == "Dados reais" else "demo"
    if new_mode != st.session_state["data_mode"]:
        st.session_state["data_mode"] = new_mode
        clear_context(st.session_state, new_mode)
        for key in list(st.session_state):
            if key.startswith(("radar_", "queue_", "search_")):
                del st.session_state[key]
    if new_mode == "demo":
        st.warning("Dados sintéticos identificados", icon=":material/science:")
    else:
        st.caption("Snapshots tratados Anatel/IBGE")

registry = json.loads((PROJECT_ROOT / "config/page_registry.json").read_text(encoding="utf-8"))
groups = registry["groups"]
pages = {
    group["name"]: [
        st.Page(item["path"], title=item["title"], icon=item["icon"]) for item in group["pages"]
    ]
    for group in groups
}

navigation = st.navigation(pages, position="hidden")
with st.sidebar:
    for group_config in groups:
        if not group_config["menu"]:
            continue
        st.caption(group_config["name"])
        for registered_page in pages[group_config["name"]]:
            st.page_link(registered_page)
    with st.expander("Exploração complementar"):
        for registered_page in pages["Contextual"]:
            st.page_link(registered_page)
navigation.run()

with st.sidebar:
    st.caption("v1.1.0 · apoio à decisão · revisão humana obrigatória")
