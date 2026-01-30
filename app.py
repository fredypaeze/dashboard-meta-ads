# ============================================================
# DASHBOARD META ADS (Excel/CSV manual) - Vivefy style
# Archivo esperado: data.xlsx (sheet: data) o CSV equivalente
# ============================================================

import re
import pandas as pd
import streamlit as st
import plotly.express as px

# ============================================================
# 1) CONFIGURACIÓN GENERAL
# ============================================================

st.set_page_config(page_title="Dashboard Meta Ads", layout="wide")

# (Opcional) CSS global liviano (sin cards HTML)
st.markdown(
    """
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    .block-container {padding-top: 1.2rem; padding-bottom: 2rem;}
    </style>
    """,
    unsafe_allow_html=True
)

FILE_PATH = "data.xlsx"
SHEET_NAME = "data"

# ============================================================
# 2) HELPERS: normalización y parsing numérico
# ============================================================

def norm_col(s: str) -> str:
    s = str(s).strip()
    s = re.sub(r"\s+", " ", s)
    return s

def to_number(series: pd.Series) -> pd.Series:
    """
    Convierte strings a número manejando formatos típicos:
    - "$ 1.234.567" -> 1234567
    - "1,234" -> 1234
    - "1.234,56" -> 1234.56
    """
    def _parse(x):
        if pd.isna(x):
            return None
        if isinstance(x, (int, float)):
            return float(x)

        x = str(x).strip()
        if x in ("", "-", "—") or x.lower() == "nan":
            return None

        x = x.replace("COP", "").replace("$", "").strip()
        x = x.replace(" ", "")
        x = re.sub(r"[^0-9\.,\-]", "", x)

        # 1.234.567  -> 1234567
        if x.count(".") >= 1 and x.count(",") == 0:
            try:
                return float(x.replace(".", ""))
            except:
                return None

        # 1,234,567 -> 1234567
        if x.count(",") >= 1 and x.count(".") == 0:
            try:
                return float(x.replace(",", ""))
            except:
                return None

        # 1234,56 -> 1234.56
        if x.count(",") == 1 and x.count(".") == 0:
            try:
                return float(x.replace(",", "."))
            except:
                return None

        # 1.234,56 -> 1234.56
        if x.count(".") >= 1 and x.count(",") == 1:
            try:
                return float(x.replace(".", "").replace(",", "."))
            except:
                return None

        try:
            return float(x)
        except:
            return None

    return series.map(_parse)

def safe_div(a, b):
    if b is None or b == 0 or pd.isna(b):
        return None
    return a / b

def fmt_int(x):
    if x is None or pd.isna(x):
        return "—"
    return f"{int(round(x)):,}".replace(",", ".")

def fmt_money(x):
    if x is None or pd.isna(x):
        return "—"
    return f"${int(round(x)):,}".replace(",", ".")

def fmt_pct(x):
    if x is None or pd.isna(x):
        return "—"
    return f"{x*100:.2f}%"

# ============================================================
# 3) CARGA Y LIMPIEZA DE DATOS
# ============================================================

@st.cache_data
def load_data():
    df = pd.read_excel(FILE_PATH, sheet_name=SHEET_NAME)
    df.columns = [norm_col(c) for c in df.columns]

    # Columnas clave
    col_date = "Inicio del informe"
    col_campaign = "Nombre de la campaña"

    # Fechas
    if col_date in df.columns:
        df[col_date] = pd.to_datetime(df[col_date], errors="coerce")

    # Numéricas
    numeric_cols = [
        "Frecuencia",
        "Alcance",
        "Impresiones",
        "Resultados",
        "Costo por resultados",
        "Importe gastado (COP)",
        "Clics (todos)",
        "Clics en el enlace",
        "C2L(%)",
        "Clics por Lead",
        "IPL (Impresiones por Lead)",
        "CPM (costo por mil impresiones) (COP)",
        "CPC (todos) (COP)",
        "CPC (costo por clic en el enlace) (COP)",
        "CTR (todos)",
        "CTR (porcentaje de clics en el enlace)",
    ]
    for c in numeric_cols:
        if c in df.columns:
            df[c] = to_number(df[c])

    # Filtrar campañas vacías
    if col_campaign in df.columns:
        df = df[df[col_campaign].notna()].copy()

    return df

# ============================================================
# 4) UI: TÍTULO + VALIDACIONES
# ============================================================

st.title("Dashboard Meta Ads - Envigado")

df = load_data()

required = [
    "Inicio del informe",
    "Nombre de la campaña",
    "Impresiones",
    "Clics (todos)",
    "Resultados",
    "Importe gastado (COP)",
]
missing = [c for c in required if c not in df.columns]
if missing:
    st.error(f"Faltan columnas requeridas en el archivo: {missing}")
    st.stop()

# ============================================================
# 5) FILTROS (SIDEBAR)
# ============================================================

st.sidebar.header("Filtros")

min_date = df["Inicio del informe"].min()
max_date = df["Inicio del informe"].max()

date_range = st.sidebar.date_input(
    "Rango de fechas",
    value=(min_date.date(), max_date.date())
)

campaigns = sorted(df["Nombre de la campaña"].dropna().unique().tolist())
sel_campaigns = st.sidebar.multiselect("Campañas", options=campaigns, default=campaigns)

df_f = df.copy()

if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
    df_f = df_f[(df_f["Inicio del informe"] >= start) & (df_f["Inicio del informe"] <= end)]

if sel_campaigns:
    df_f = df_f[df_f["Nombre de la campaña"].isin(sel_campaigns)]

# ============================================================
# 6) KPI MASTER (sumatorias + ratios recalculados)
# ============================================================

impr = df_f["Impresiones"].sum(skipna=True)
reach = df_f["Alcance"].sum(skipna=True) if "Alcance" in df_f.columns else None
freq_avg = df_f["Frecuencia"].mean(skipna=True) if "Frecuencia" in df_f.columns else None

clicks_all = df_f["Clics (todos)"].sum(skipna=True)
clicks_link = df_f["Clics en el enlace"].sum(skipna=True) if "Clics en el enlace" in df_f.columns else None

leads = df_f["Resultados"].sum(skipna=True)
spend = df_f["Importe gastado (COP)"].sum(skipna=True)

ctr_all = safe_div(clicks_all, impr)
ctr_link = safe_div(clicks_link, impr) if clicks_link is not None else None

cpc_all = safe_div(spend, clicks_all)
cpc_link = safe_div(spend, clicks_link) if clicks_link else None

cpl = safe_div(spend, leads)
cpm = safe_div(spend, (impr / 1000)) if impr else None

c2l_all = safe_div(leads, clicks_all)
c2l_link = safe_div(leads, clicks_link) if clicks_link else None

ipl = safe_div(impr, leads)
clicks_per_lead_link = safe_div(clicks_link, leads) if clicks_link else None

# ============================================================
# 7) KPIS EN PANTALLA (2 filas)
# ============================================================

st.subheader("Resumen general")

r1 = st.columns(6)
r1[0].metric("Impresiones", fmt_int(impr))
r1[1].metric("Alcance", fmt_int(reach))
r1[2].metric("Frecuencia (prom)", f"{freq_avg:.2f}" if freq_avg is not None else "—")
r1[3].metric("Clicks (todos)", fmt_int(clicks_all))
r1[4].metric("Clicks (enlace)", fmt_int(clicks_link))
r1[5].metric("Leads", fmt_int(leads))

r2 = st.columns(6)
r2[0].metric("Gasto (COP)", fmt_money(spend))
r2[1].metric("CPL", fmt_money(cpl))
r2[2].metric("CTR (todos)", fmt_pct(ctr_all))
r2[3].metric("CTR (enlace)", fmt_pct(ctr_link))
r2[4].metric("CPC (todos)", fmt_money(cpc_all))
r2[5].metric("CPM", fmt_money(cpm))

st.divider()

# ============================================================
# 8) HERO: EMBUDO TIPO BLOQUES (MARKETERO)
# ============================================================

import plotly.graph_objects as go

st.subheader("Embudo de rendimiento (Impresiones → Clicks → Leads)")

# Evitar división por cero
base = impr if impr and impr > 0 else 1

funnel_labels = ["Impresiones", "Clicks (todos)", "Leads"]
import math
funnel_values = [
    max(1.0, math.log10(max(impr, 1)) * 10),
    max(1.0, math.log10(max(clicks_all, 1)) * 10),
    max(1.0, math.log10(max(leads, 1)) * 10),
]



# Porcentajes vs etapa anterior y vs impresiones
pct_vs_prev = [
    1.0,
    (clicks_all / impr) if impr else 0,
    (leads / clicks_all) if clicks_all else 0
]
pct_vs_base = [
    1.0,
    (clicks_all / base),
    (leads / base)
]

fig_funnel = go.Figure(
    go.Funnelarea(
        text=funnel_labels,
        values=funnel_values,
        textinfo="text+value+percent",
        textposition="inside",
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Valor: %{customdata:,}<br>"
            "Vs Impresiones: %{percentInitial:.2%}<br>"
            "<extra></extra>"
        ),
    )
)

fig_funnel.update_layout(
    height=520,
    margin=dict(l=10, r=10, t=10, b=10),
)

st.plotly_chart(fig_funnel, use_container_width=True)

st.caption(
    f"Conversión Clicks→Leads (todos): {fmt_pct(c2l_all)} | "
    f"Conversión Clicks→Leads (enlace): {fmt_pct(c2l_link)} | "
    f"IPL (Impresiones/Lead): {fmt_int(ipl)}"
)

st.divider()

# ============================================================
# 9) SERIE DE TIEMPO (Leads por día)
# ============================================================

st.subheader("Leads por día")

ts = (
    df_f.groupby("Inicio del informe", as_index=False)
        .agg({"Resultados": "sum", "Importe gastado (COP)": "sum", "Impresiones": "sum", "Clics (todos)": "sum"})
        .sort_values("Inicio del informe")
)

fig_ts = px.line(ts, x="Inicio del informe", y="Resultados")
fig_ts.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=320)
st.plotly_chart(fig_ts, use_container_width=True)

# ============================================================
# 10) RANKING POR CAMPAÑA (tabla + métricas derivadas)
# ============================================================

st.subheader("Ranking por campaña (periodo filtrado)")

agg = (
    df_f.groupby("Nombre de la campaña", as_index=False)
        .agg({
            "Impresiones": "sum",
            "Clics (todos)": "sum",
            "Clics en el enlace": "sum" if "Clics en el enlace" in df_f.columns else "sum",
            "Resultados": "sum",
            "Importe gastado (COP)": "sum"
        })
)

agg["CTR (todos)"] = agg.apply(lambda r: safe_div(r["Clics (todos)"], r["Impresiones"]), axis=1)
agg["CPL (COP)"] = agg.apply(lambda r: safe_div(r["Importe gastado (COP)"], r["Resultados"]), axis=1)
agg["CPC (todos) (COP)"] = agg.apply(lambda r: safe_div(r["Importe gastado (COP)"], r["Clics (todos)"]), axis=1)

agg = agg.sort_values("Resultados", ascending=False)

st.dataframe(agg, use_container_width=True, hide_index=True)

st.divider()

# ============================================================
# 11) GRÁFICO “WOW” MARKETING: Volumen vs Eficiencia
#     (Leads vs CPL) + tamaño por gasto
# ============================================================

st.subheader("Volumen vs eficiencia (Leads vs CPL)")

bubble = agg.copy()
bubble = bubble[(bubble["Resultados"].fillna(0) > 0) & (bubble["CPL (COP)"].notna())].copy()

if not bubble.empty:
    fig_bubble = px.scatter(
        bubble,
        x="Resultados",
        y="CPL (COP)",
        size="Importe gastado (COP)",
        hover_name="Nombre de la campaña",
        hover_data=["Impresiones", "Clics (todos)", "CTR (todos)", "CPC (todos) (COP)"],
    )
    fig_bubble.update_layout(height=420, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig_bubble, use_container_width=True)
else:
    st.info("No hay suficientes datos (leads>0) para construir el gráfico de burbujas.")

st.divider()

# ============================================================
# 12) DONUTS: % Gasto y % Leads por campaña
# ============================================================

st.subheader("Distribución por campaña")

d1, d2 = st.columns(2)

# % gasto
pie_spend = agg.copy()
pie_spend = pie_spend[pie_spend["Importe gastado (COP)"].fillna(0) > 0]
if not pie_spend.empty:
    fig_p1 = px.pie(
        pie_spend,
        names="Nombre de la campaña",
        values="Importe gastado (COP)",
        hole=0.55,
    )
    fig_p1.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), showlegend=False)
    d1.plotly_chart(fig_p1, use_container_width=True)
else:
    d1.info("No hay gasto > 0 en el filtro actual.")

# % leads
pie_leads = agg.copy()
pie_leads = pie_leads[pie_leads["Resultados"].fillna(0) > 0]
if not pie_leads.empty:
    fig_p2 = px.pie(
        pie_leads,
        names="Nombre de la campaña",
        values="Resultados",
        hole=0.55,
    )
    fig_p2.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), showlegend=False)
    d2.plotly_chart(fig_p2, use_container_width=True)
else:
    d2.info("No hay leads > 0 en el filtro actual.")

st.caption("Nota: CTR/CPC/CPL se recalculan desde sumatorias del periodo filtrado (no se promedian ratios).")
