from __future__ import annotations

import json
from pathlib import Path

import branca.colormap as cm
import folium
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium


APP_DIR = Path(__file__).resolve().parent
DATA_FILE = APP_DIR / "tabela_oup4.xlsx"
GEOJSON_FILE = APP_DIR / "data" / "br_municipios.geojson"

DELTA_LABELS = {
    "delta_parda": "Delta populacao parda, 2010-2022",
    "delta_indigena": "Delta populacao indigena, 2010-2022",
    "delta_branca": "Delta populacao branca, 2010-2022",
}

DISPLAY_COLUMNS = [
    "Municipio",
    "UF",
    "regiao",
    "populacao",
    "grupo_racial",
    "delta_parda",
    "delta_indigena",
    "delta_branca",
]

UF_TO_REGION = {
    "AC": "Norte",
    "AP": "Norte",
    "AM": "Norte",
    "PA": "Norte",
    "RO": "Norte",
    "RR": "Norte",
    "TO": "Norte",
    "AL": "Nordeste",
    "BA": "Nordeste",
    "CE": "Nordeste",
    "MA": "Nordeste",
    "PB": "Nordeste",
    "PE": "Nordeste",
    "PI": "Nordeste",
    "RN": "Nordeste",
    "SE": "Nordeste",
    "DF": "Centro Oeste",
    "GO": "Centro Oeste",
    "MS": "Centro Oeste",
    "MT": "Centro Oeste",
    "ES": "Sudeste",
    "MG": "Sudeste",
    "RJ": "Sudeste",
    "SP": "Sudeste",
    "PR": "Sul",
    "RS": "Sul",
    "SC": "Sul",
}


st.set_page_config(
    page_title="Prof Fernando Miramontes Forattini",
    page_icon=":bar_chart:",
    layout="wide",
)


@st.cache_data(show_spinner=False)
def load_table() -> pd.DataFrame:
    df = pd.read_excel(DATA_FILE, sheet_name="municipios")
    df = df.copy()
    df["codigo6"] = df["codigo"].astype("Int64").astype(str).str.zfill(6)

    for column in DELTA_LABELS:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df["Municipio"] = df["Municipio"].astype(str).str.title()
    df["UF"] = df["UF"].astype(str).str.upper()
    df["populacao"] = pd.to_numeric(df["populacao"], errors="coerce")
    df["regiao"] = df["UF"].map(UF_TO_REGION).fillna("Sem regiao")
    df["grupo_racial"] = (
        df["grupo_racial"]
        .fillna("Sem classificacao")
        .astype(str)
        .str.replace("_", " ")
        .str.title()
    )
    return df


@st.cache_data(show_spinner=False)
def load_geojson() -> dict:
    with GEOJSON_FILE.open(encoding="utf-8") as file:
        geojson = json.load(file)

    for feature in geojson["features"]:
        codarea = str(feature["properties"]["codarea"])
        feature["properties"]["codigo6"] = codarea[:6]

    return geojson


def filter_geojson(geojson: dict, codes: set[str]) -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            feature
            for feature in geojson["features"]
            if feature["properties"].get("codigo6") in codes
        ],
    }


def format_delta(value: float | None) -> str:
    if pd.isna(value):
        return "-"
    return f"{value:+.2f} p.p."


def format_population(value: float | None) -> str:
    if pd.isna(value):
        return "-"
    return f"{int(value):,}".replace(",", ".")


def build_map(df: pd.DataFrame, geojson: dict, metric: str):
    map_df = df.dropna(subset=[metric]).copy()
    local_geojson = filter_geojson(geojson, set(map_df["codigo6"]))
    color_limit = float(map_df[metric].abs().quantile(0.98))
    if not color_limit or pd.isna(color_limit):
        color_limit = float(map_df[metric].abs().max() or 1)

    fig = px.choropleth(
        map_df,
        geojson=local_geojson,
        locations="codigo6",
        featureidkey="properties.codigo6",
        color=metric,
        color_continuous_scale="RdBu_r",
        range_color=(-color_limit, color_limit),
        hover_name="Municipio",
        hover_data={
            "codigo6": False,
            "UF": True,
            "regiao": True,
            "populacao": ":,",
            "grupo_racial": True,
            metric: ":.2f",
        },
        labels={metric: "Delta em pontos percentuais"},
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(
        height=690,
        margin={"r": 0, "t": 0, "l": 0, "b": 0},
        coloraxis_colorbar={
            "title": "p.p.",
            "ticksuffix": "",
            "len": 0.72,
        },
    )
    return fig, map_df


def build_folium_map(df: pd.DataFrame, geojson: dict, metric: str) -> tuple[folium.Map, pd.DataFrame]:
    map_df = df.dropna(subset=[metric]).copy()
    local_geojson = filter_geojson(geojson, set(map_df["codigo6"]))
    data_by_code = map_df.set_index("codigo6")[
        ["Municipio", "UF", "regiao", "populacao", "grupo_racial", metric]
    ].to_dict("index")

    color_limit = float(map_df[metric].abs().quantile(0.98))
    if not color_limit or pd.isna(color_limit):
        color_limit = float(map_df[metric].abs().max() or 1)

    colormap = cm.LinearColormap(
        colors=["#2166ac", "#f7f7f7", "#b2182b"],
        vmin=-color_limit,
        vmax=color_limit,
        caption="Delta em pontos percentuais",
    )

    for feature in local_geojson["features"]:
        code = feature["properties"]["codigo6"]
        row = data_by_code.get(code, {})
        value = row.get(metric)
        feature["properties"].update(
            {
                "municipio": row.get("Municipio", ""),
                "uf": row.get("UF", ""),
                "regiao": row.get("regiao", ""),
                "populacao_fmt": format_population(row.get("populacao")),
                "grupo_racial": row.get("grupo_racial", ""),
                "delta": value,
                "delta_fmt": format_delta(value),
            }
        )

    mapa = folium.Map(
        location=[-14.2, -51.9],
        zoom_start=4,
        tiles=None,
        control_scale=True,
        prefer_canvas=True,
    )
    folium.TileLayer("cartodbpositron", name="Base", control=False).add_to(mapa)

    def style_function(feature: dict) -> dict:
        value = feature["properties"].get("delta")
        color = "#d9d9d9" if value is None or pd.isna(value) else colormap(value)
        return {
            "fillColor": color,
            "color": "#666666",
            "weight": 0.25,
            "fillOpacity": 0.82,
        }

    def highlight_function(_: dict) -> dict:
        return {"weight": 1.6, "color": "#111111", "fillOpacity": 0.95}

    folium.GeoJson(
        local_geojson,
        name=DELTA_LABELS[metric],
        style_function=style_function,
        highlight_function=highlight_function,
        tooltip=folium.GeoJsonTooltip(
            fields=["municipio", "uf", "regiao", "populacao_fmt", "grupo_racial", "delta_fmt"],
            aliases=["Municipio", "UF", "Regiao", "Populacao", "Grupo racial", "Delta"],
            sticky=False,
        ),
    ).add_to(mapa)
    colormap.add_to(mapa)
    mapa.fit_bounds([[-34.0, -74.0], [6.0, -34.0]])
    return mapa, map_df


def sidebar_filters(df: pd.DataFrame) -> tuple[str, pd.DataFrame]:
    st.sidebar.header("Controles")
    metric = st.sidebar.selectbox(
        "Delta no mapa",
        options=list(DELTA_LABELS),
        format_func=lambda value: DELTA_LABELS[value],
    )

    region_options = ["Todas"] + sorted(df["regiao"].dropna().unique())
    selected_region = st.sidebar.selectbox(
        "Regiao",
        region_options,
    )
    group_options = ["Todos"] + sorted(df["grupo_racial"].dropna().unique())
    selected_group = st.sidebar.selectbox(
        "Grupo racial",
        group_options,
    )

    filtered = df.copy()
    if selected_region != "Todas":
        filtered = filtered[filtered["regiao"] == selected_region]
    if selected_group != "Todos":
        filtered = filtered[filtered["grupo_racial"] == selected_group]

    return metric, filtered


def show_summary_cards(map_df: pd.DataFrame, metric: str) -> None:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Municipios no mapa", f"{len(map_df):,}".replace(",", "."))
    col2.metric("Media simples", format_delta(map_df[metric].mean()))
    col3.metric("Maior aumento", format_delta(map_df[metric].max()))
    col4.metric("Maior queda", format_delta(map_df[metric].min()))


def show_ranking(df: pd.DataFrame, metric: str, ranking_size: int) -> None:
    ranking_df = df.dropna(subset=[metric]).copy()
    positive = ranking_df.nlargest(ranking_size, metric)
    negative = ranking_df.nsmallest(ranking_size, metric).sort_values(metric)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Maiores aumentos")
        fig_pos = px.bar(
            positive.sort_values(metric),
            x=metric,
            y="Municipio",
            color=metric,
            color_continuous_scale="Reds",
            orientation="h",
            hover_data=["UF", "regiao", "populacao", "grupo_racial"],
            labels={metric: "pontos percentuais", "Municipio": ""},
            height=420,
        )
        fig_pos.update_layout(showlegend=False, margin={"r": 10, "t": 10, "l": 10, "b": 10})
        st.plotly_chart(fig_pos, width="stretch")

    with col2:
        st.subheader("Maiores quedas")
        fig_neg = px.bar(
            negative,
            x=metric,
            y="Municipio",
            color=metric,
            color_continuous_scale="Blues_r",
            orientation="h",
            hover_data=["UF", "regiao", "populacao", "grupo_racial"],
            labels={metric: "pontos percentuais", "Municipio": ""},
            height=420,
        )
        fig_neg.update_layout(showlegend=False, margin={"r": 10, "t": 10, "l": 10, "b": 10})
        st.plotly_chart(fig_neg, width="stretch")

    st.subheader("Tabela filtrada")
    table = ranking_df[DISPLAY_COLUMNS].sort_values(metric, ascending=False)
    st.dataframe(
        table,
        width="stretch",
        hide_index=True,
        column_config={
            "populacao": st.column_config.NumberColumn("populacao", format="%d"),
            "delta_parda": st.column_config.NumberColumn("delta_parda", format="%.2f"),
            "delta_indigena": st.column_config.NumberColumn("delta_indigena", format="%.2f"),
            "delta_branca": st.column_config.NumberColumn("delta_branca", format="%.2f"),
        },
    )


def main() -> None:
    if not DATA_FILE.exists():
        st.error(f"Nao encontrei a planilha: {DATA_FILE.name}")
        st.stop()
    if not GEOJSON_FILE.exists():
        st.error(f"Nao encontrei a malha municipal: {GEOJSON_FILE}")
        st.stop()

    df = load_table()
    geojson = load_geojson()
    metric, filtered = sidebar_filters(df)

    st.title("Prof Fernando Miramontes Forattini")
    st.subheader("Exemplo aos alunos da PUC de como usar Streamlit em projecao de mapa")
    st.caption("Mapa municipal dos deltas raciais da tabela `tabela_oup4.xlsx`.")

    tab_map, tab_ranking = st.tabs(["Mapa", "Ranking e tabela"])

    with tab_map:
        st.subheader(DELTA_LABELS[metric])
        if filtered.empty:
            st.warning("Nenhum municipio passou pelos filtros atuais.")
        else:
            mapa, map_df = build_folium_map(filtered, geojson, metric)
            show_summary_cards(map_df, metric)
            st_folium(mapa, use_container_width=True, height=690, returned_objects=[])
            st.caption(
                "Cores indicam a mudanca em pontos percentuais. A escala e centrada em zero "
                "e limitada pelo percentil 98 para reduzir o efeito de valores extremos."
            )

    with tab_ranking:
        if filtered.empty:
            st.warning("Nenhum municipio passou pelos filtros atuais.")
        else:
            show_ranking(filtered, metric, ranking_size=12)


if __name__ == "__main__":
    main()
