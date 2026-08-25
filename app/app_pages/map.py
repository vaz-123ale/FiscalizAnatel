"""Mapa municipal interativo conectado aos snapshots processados."""

import geopandas as gpd
import pandas as pd
import pydeck as pdk
import streamlit as st
from ui_shared import (
    DATABASE,
    PROJECT_ROOT,
    cached_map_metrics,
    database_revision,
    require_database,
)

MESH = PROJECT_ROOT / "data/processed/municipalities_rj_2025.parquet"

st.title("Mapa regulatório")
st.caption(
    "Malha municipal IBGE 2025 cruzada por código IBGE com acessos declarados à Anatel. "
    "Os marcadores representam municípios, não endereços físicos nem cobertura de rede."
)
require_database()
if not MESH.exists():
    st.error("Malha municipal não encontrada. Execute `python scripts/process_ibge.py`.")
    st.stop()


@st.cache_data
def load_mesh(path: str, revision: int) -> gpd.GeoDataFrame:
    mesh = gpd.read_parquet(path)[
        ["municipality_code", "municipality_name", "AREA_KM2", "mesh_year", "geometry"]
    ].copy()
    mesh["municipality_code"] = mesh["municipality_code"].astype(str)
    return mesh


def prepare_map(mesh: gpd.GeoDataFrame, indicators: pd.DataFrame) -> gpd.GeoDataFrame:
    data = mesh.merge(indicators, on="municipality_code", how="left", suffixes=("", "_data"))
    data["municipality_name"] = data["municipality_name_data"].fillna(data["municipality_name"])
    data = data.drop(columns=["municipality_name_data"])
    data["provider_count"] = data["provider_count"].fillna(0).astype(int)
    data["access_months"] = data["access_months"].fillna(0).astype(float)
    maximum = max(float(data["access_months"].max()), 1.0)
    data["intensity"] = (data["access_months"] / maximum).pow(0.35)
    points = data.to_crs(3857).geometry.representative_point()
    points = gpd.GeoSeries(points, crs=3857).to_crs(4674)
    data["longitude"] = points.x
    data["latitude"] = points.y
    data["access_months_label"] = data["access_months"].map(
        lambda value: f"{value:,.0f}".replace(",", ".")
    )
    data["latest_reference_label"] = (
        pd.to_datetime(data["latest_reference_date"], errors="coerce")
        .dt.strftime("%m/%Y")
        .fillna("Sem declaração no recorte")
    )
    return data


municipalities = load_mesh(str(MESH), MESH.stat().st_mtime_ns)
available_names = sorted(municipalities["municipality_name"].dropna().unique())
with st.sidebar:
    selected_names = st.multiselect("Municípios", available_names)
    minimum_providers = st.number_input("Mínimo de prestadoras", min_value=0, value=0, step=1)
    auto_refresh = st.toggle("Atualização automática", value=True)


@st.fragment(run_every="60s" if auto_refresh else None)
def live_map() -> None:
    revision = database_revision()
    indicators = cached_map_metrics(str(DATABASE), revision)
    mapped = prepare_map(municipalities, indicators)
    if selected_names:
        mapped = mapped[mapped["municipality_name"].isin(selected_names)]
    mapped = mapped[mapped["provider_count"] >= minimum_providers]

    with st.container(horizontal=True):
        st.metric("Municípios exibidos", len(mapped), border=True)
        st.metric("Prestadoras distintas", int(mapped["provider_count"].sum()), border=True)
        latest = pd.to_datetime(mapped["latest_reference_date"], errors="coerce").max()
        latest_label = latest.strftime("%m/%Y") if pd.notna(latest) else "—"
        st.metric("Referência mais recente", latest_label, border=True)

    render_data = mapped.drop(columns=["latest_reference_date"])
    polygon_data = render_data.to_json(drop_id=True)
    point_data = render_data.drop(columns="geometry").to_dict(orient="records")
    layers = [
        pdk.Layer(
            "GeoJsonLayer",
            id="municipal-boundaries",
            data=polygon_data,
            get_fill_color=(
                "[25 + 35 * properties.intensity, 90 + 105 * properties.intensity, 170, 90]"
            ),
            get_line_color=[185, 210, 235, 180],
            line_width_min_pixels=1,
            pickable=True,
        ),
        pdk.Layer(
            "ScatterplotLayer",
            id="municipality-markers",
            data=point_data,
            get_position="[longitude, latitude]",
            get_radius="3500 + 6500 * intensity",
            radius_min_pixels=4,
            radius_max_pixels=18,
            get_fill_color=[18, 170, 130, 210],
            get_line_color=[255, 255, 255, 230],
            line_width_min_pixels=1,
            stroked=True,
            pickable=True,
        ),
    ]
    tooltip = {
        "html": "<b>{municipality_name}</b><br/>Código IBGE: {municipality_code}"
        "<br/>Prestadoras: {provider_count}<br/>Acessos-mês: {access_months_label}"
        "<br/>Última referência: {latest_reference_label}"
    }
    deck = pdk.Deck(
        map_style=None,
        initial_view_state=pdk.ViewState(latitude=-22.25, longitude=-42.65, zoom=6.4),
        layers=layers,
        tooltip=tooltip,
    )
    st.pydeck_chart(deck, height=610, key="regulatory_map")
    st.caption(
        f"Banco local verificado às {pd.Timestamp.now(tz='America/Sao_Paulo'):%H:%M:%S}. "
        "Atualização automática não torna as fontes externas instantâneas."
    )


live_map()
