"""
Graficos de Analise Exploratoria para o Observatorio do Emprego.

Todos os graficos seguem o tema Cyber Emerald (dark mode)
e utilizam Plotly para interatividade.
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots


# ============================================================
# PALETA DE CORES (Cyber Emerald)
# ============================================================
EMERALD = "#00F5A0"
CORAL = "#FF6B6B"
CYAN = "#00D4FF"
AMBER = "#FFB347"
PURPLE = "#B794F6"
BG_DARK = "#05070A"
CARD_BG = "#0D1117"
TEXT = "#E6EDF3"
GRID = "#1C2333"

PALETTE = [EMERALD, CYAN, AMBER, PURPLE, CORAL, "#FF85A2", "#69DB7C", "#FFD43B"]


def apply_layout(fig, title: str = "", height: int = 400):
    """Aplica o layout padrao Cyber Emerald a um grafico Plotly."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color=TEXT)),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT, size=12),
        height=height,
        margin=dict(l=40, r=20, t=50, b=40),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=TEXT, size=11),
        ),
        xaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
        yaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
    )
    return fig


# ============================================================
# GRAFICOS DE VISAO GERAL
# ============================================================

def saldo_mensal_chart(df: pd.DataFrame) -> go.Figure:
    """Saldo de empregos (Admissoes - Desligamentos) por mes."""
    saldo = df.groupby("competencia")["saldomovimentacao"].sum().reset_index()
    saldo.columns = ["Mes", "Saldo"]

    fig = go.Figure()
    colors = [EMERALD if v >= 0 else CORAL for v in saldo["Saldo"]]
    fig.add_trace(go.Bar(
        x=saldo["Mes"],
        y=saldo["Saldo"],
        marker_color=colors,
        text=saldo["Saldo"].apply(lambda x: f"{x:+,.0f}"),
        textposition="outside",
        textfont=dict(size=10),
    ))
    return apply_layout(fig, "Saldo Mensal de Empregos", height=420)


def admissoes_desligamentos_chart(df: pd.DataFrame) -> go.Figure:
    """Comparativo mensal de admissoes vs desligamentos."""
    adm = df[df["saldomovimentacao"] == 1].groupby("competencia").size().reset_index(name="Admissoes")
    des = df[df["saldomovimentacao"] == -1].groupby("competencia").size().reset_index(name="Desligamentos")
    merged = adm.merge(des, on="competencia", how="outer").fillna(0).sort_values("competencia")

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=merged["competencia"], y=merged["Admissoes"],
        name="Admissoes", line=dict(color=EMERALD, width=3),
        mode="lines+markers",
    ))
    fig.add_trace(go.Scatter(
        x=merged["competencia"], y=merged["Desligamentos"],
        name="Desligamentos", line=dict(color=CORAL, width=3),
        mode="lines+markers",
    ))
    return apply_layout(fig, "Admissoes vs Desligamentos", height=420)


def saldo_acumulado_chart(df: pd.DataFrame) -> go.Figure:
    """Saldo acumulado ao longo do periodo."""
    saldo = df.groupby("competencia")["saldomovimentacao"].sum().sort_index().cumsum().reset_index()
    saldo.columns = ["Mes", "Saldo Acumulado"]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=saldo["Mes"], y=saldo["Saldo Acumulado"],
        fill="tozeroy",
        line=dict(color=EMERALD, width=2),
        fillcolor="rgba(0, 245, 160, 0.15)",
    ))
    return apply_layout(fig, "Saldo Acumulado de Empregos")


# ============================================================
# GRAFICOS REGIONAIS
# ============================================================

def saldo_por_uf_chart(df: pd.DataFrame, top_n: int = 15) -> go.Figure:
    """Top N UFs por saldo de empregos."""
    saldo = df.groupby("uf_nome")["saldomovimentacao"].sum().sort_values(ascending=True)
    saldo = saldo.tail(top_n)

    colors = [EMERALD if v >= 0 else CORAL for v in saldo.values]
    fig = go.Figure(go.Bar(
        x=saldo.values, y=saldo.index,
        orientation="h",
        marker_color=colors,
        text=[f"{v:+,.0f}" for v in saldo.values],
        textposition="outside",
        textfont=dict(size=10),
    ))
    return apply_layout(fig, f"Saldo por Estado (Top {top_n})", height=500)


def saldo_por_regiao_chart(df: pd.DataFrame) -> go.Figure:
    """Saldo de empregos por regiao."""
    saldo = df.groupby("regiao_nome")["saldomovimentacao"].sum().sort_values(ascending=False).reset_index()
    saldo.columns = ["Regiao", "Saldo"]

    fig = px.pie(
        saldo, names="Regiao", values="Saldo",
        color_discrete_sequence=PALETTE,
        hole=0.5,
    )
    fig.update_traces(
        textinfo="label+percent",
        textfont_size=12,
    )
    return apply_layout(fig, "Distribuicao por Regiao")


# ============================================================
# GRAFICOS SETORIAIS
# ============================================================

def saldo_por_setor_chart(df: pd.DataFrame, top_n: int = 12) -> go.Figure:
    """Top setores (CNAE) por saldo."""
    saldo = df.groupby("setor")["saldomovimentacao"].sum().sort_values(ascending=True)
    saldo = saldo.tail(top_n)

    colors = [EMERALD if v >= 0 else CORAL for v in saldo.values]
    fig = go.Figure(go.Bar(
        x=saldo.values, y=saldo.index,
        orientation="h",
        marker_color=colors,
        text=[f"{v:+,.0f}" for v in saldo.values],
        textposition="outside",
        textfont=dict(size=10),
    ))
    return apply_layout(fig, f"Saldo por Setor Economico (Top {top_n})", height=480)


def evolucao_setor_chart(df: pd.DataFrame, top_n: int = 5) -> go.Figure:
    """Evolucao mensal dos setores que mais contrataram."""
    top_setores = (
        df.groupby("setor")["saldomovimentacao"]
        .sum()
        .nlargest(top_n)
        .index.tolist()
    )
    filt = df[df["setor"].isin(top_setores)]
    evo = filt.groupby(["competencia", "setor"])["saldomovimentacao"].sum().reset_index()

    fig = px.line(
        evo, x="competencia", y="saldomovimentacao",
        color="setor", color_discrete_sequence=PALETTE,
        markers=True,
    )
    return apply_layout(fig, f"Evolucao dos Top {top_n} Setores", height=420)


# ============================================================
# GRAFICOS SALARIAIS
# ============================================================

def salario_medio_mensal_chart(df: pd.DataFrame) -> go.Figure:
    """Evolucao do salario medio de admissao ao longo dos meses."""
    adm = df[df["saldomovimentacao"] == 1]
    sal = adm.groupby("competencia")["salario"].mean().reset_index()
    sal.columns = ["Mes", "Salario Medio"]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=sal["Mes"], y=sal["Salario Medio"],
        line=dict(color=AMBER, width=3),
        mode="lines+markers",
        text=sal["Salario Medio"].apply(lambda x: f"R$ {x:,.0f}"),
        textposition="top center",
    ))
    return apply_layout(fig, "Salario Medio de Admissao (Mensal)")


def salario_por_escolaridade_chart(df: pd.DataFrame) -> go.Figure:
    """Salario medio de admissao por nivel de escolaridade."""
    adm = df[df["saldomovimentacao"] == 1]
    sal = adm.groupby("escolaridade")["salario"].mean().sort_values(ascending=True).reset_index()

    fig = go.Figure(go.Bar(
        x=sal["salario"], y=sal["escolaridade"],
        orientation="h",
        marker_color=CYAN,
        text=sal["salario"].apply(lambda x: f"R$ {x:,.0f}"),
        textposition="outside",
        textfont=dict(size=10),
    ))
    return apply_layout(fig, "Salario Medio por Escolaridade", height=400)


def salario_por_setor_chart(df: pd.DataFrame, top_n: int = 10) -> go.Figure:
    """Salario medio de admissao por setor."""
    adm = df[df["saldomovimentacao"] == 1]
    sal = (
        adm.groupby("setor")["salario"]
        .agg(["mean", "count"])
        .reset_index()
    )
    sal = sal[sal["count"] >= 100]  # Filtrar setores com amostra minima
    sal = sal.sort_values("mean", ascending=True).tail(top_n)

    fig = go.Figure(go.Bar(
        x=sal["mean"], y=sal["setor"],
        orientation="h",
        marker_color=PURPLE,
        text=sal["mean"].apply(lambda x: f"R$ {x:,.0f}"),
        textposition="outside",
        textfont=dict(size=10),
    ))
    return apply_layout(fig, f"Salario Medio por Setor (Top {top_n})", height=420)


# ============================================================
# GRAFICOS DEMOGRAFICOS
# ============================================================

def admissoes_por_sexo_chart(df: pd.DataFrame) -> go.Figure:
    """Proporcao de admissoes por sexo."""
    adm = df[df["saldomovimentacao"] == 1]
    contagem = adm["sexo_nome"].value_counts().reset_index()
    contagem.columns = ["Sexo", "Total"]

    fig = px.pie(
        contagem, names="Sexo", values="Total",
        color_discrete_sequence=[EMERALD, CORAL],
        hole=0.5,
    )
    fig.update_traces(textinfo="label+percent", textfont_size=13)
    return apply_layout(fig, "Admissoes por Sexo")


def admissoes_por_faixa_etaria_chart(df: pd.DataFrame) -> go.Figure:
    """Distribuicao de admissoes por faixa etaria."""
    adm = df[df["saldomovimentacao"] == 1]
    faixa = adm["faixa_etaria"].value_counts().sort_index().reset_index()
    faixa.columns = ["Faixa Etaria", "Total"]

    fig = go.Figure(go.Bar(
        x=faixa["Faixa Etaria"].astype(str),
        y=faixa["Total"],
        marker_color=CYAN,
        text=faixa["Total"].apply(lambda x: f"{x:,.0f}"),
        textposition="outside",
        textfont=dict(size=10),
    ))
    return apply_layout(fig, "Admissoes por Faixa Etaria", height=380)


def admissoes_por_raca_chart(df: pd.DataFrame) -> go.Figure:
    """Distribuicao de admissoes por raca/cor."""
    adm = df[df["saldomovimentacao"] == 1]
    raca = adm["raca_nome"].value_counts().reset_index()
    raca.columns = ["Raca/Cor", "Total"]

    fig = px.pie(
        raca, names="Raca/Cor", values="Total",
        color_discrete_sequence=PALETTE,
        hole=0.5,
    )
    fig.update_traces(textinfo="label+percent", textfont_size=12)
    return apply_layout(fig, "Admissoes por Raca/Cor")
