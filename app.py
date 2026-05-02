"""Observatorio do Emprego Brasil — Dashboard Streamlit.

Analisa microdados do Novo CAGED (2025-2026) para identificar
tendencias de contratacoes, salarios e setores em crescimento.
"""

import sys
from pathlib import Path

import streamlit as st
import pandas as pd
import numpy as np

# Diretorio base
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from src.data_loader import (
    carregar_parquet,
    gerar_dados_exemplo,
    enriquecer_dados,
    CBO_NOMES,
    SECAO_CNAE,
)
from src.eda import (
    saldo_mensal_chart,
    admissoes_desligamentos_chart,
    saldo_acumulado_chart,
    saldo_por_uf_chart,
    saldo_por_regiao_chart,
    saldo_por_setor_chart,
    evolucao_setor_chart,
    salario_medio_mensal_chart,
    salario_por_escolaridade_chart,
    salario_por_setor_chart,
    admissoes_por_sexo_chart,
    admissoes_por_faixa_etaria_chart,
    admissoes_por_raca_chart,
)
from src.forecasting import (
    preparar_serie_temporal,
    treinar_prophet,
    forecast_chart,
    metricas_forecast,
    PROPHET_AVAILABLE,
)

# ============================================================
# CONFIG
# ============================================================
st.set_page_config(
    page_title="Observatorio do Emprego",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="collapsed",
)

with open(BASE_DIR / "src" / "styles.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


# ============================================================
# CACHE: Dados
# ============================================================
PARQUET_PATH = BASE_DIR / "data" / "processed" / "caged_2025_2026.parquet"


@st.cache_data(show_spinner=False)
def load_data():
    """Carrega dados do Parquet ou gera dataset de exemplo."""
    if PARQUET_PATH.exists():
        df = carregar_parquet(str(PARQUET_PATH))
        # Se nao tem colunas enriquecidas, enriquecer
        if "uf_nome" not in df.columns:
            df = enriquecer_dados(df)
        return df, False
    else:
        # Gerar dados de exemplo para desenvolvimento
        output = str(PARQUET_PATH)
        gerar_dados_exemplo(output, n_registros=500_000)
        df = carregar_parquet(output)
        return df, True


# ============================================================
# KPI Helper
# ============================================================
def kpi_card(label: str, value: str, danger: bool = False, positive: bool = False):
    cls = "kpi-card"
    if danger:
        cls += " kpi-danger"
    elif positive:
        cls += " kpi-positive"
    return f"""
    <div class="{cls}">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
    </div>
    """


# ============================================================
# CARREGAR DADOS
# ============================================================
with st.spinner("Carregando dados do CAGED..."):
    df, is_sample = load_data()

if is_sample:
    st.warning(
        "Dados de exemplo gerados automaticamente (500k registros sinteticos). "
        "Para usar dados reais, baixe os microdados de "
        "ftp://ftp.mtps.gov.br/pdet/microdados/NOVO CAGED/ "
        "e processe com o script ETL.",
        icon=None,
    )


# ============================================================
# HEADER
# ============================================================
st.markdown("## Observatorio do Emprego Brasil")
st.markdown("Analise do mercado de trabalho com microdados do Novo CAGED -- 2025/2026")

# ============================================================
# METRICAS GLOBAIS (KPIs)
# ============================================================
total_mov = len(df)
saldo_total = df["saldomovimentacao"].sum()
admissoes_total = (df["saldomovimentacao"] == 1).sum()
deslig_total = (df["saldomovimentacao"] == -1).sum()
salario_medio = df.loc[df["saldomovimentacao"] == 1, "salario"].mean()
meses_disponiveis = df["competencia"].nunique()

cols_kpi = st.columns(5)
with cols_kpi[0]:
    st.markdown(kpi_card("Total de Movimentacoes", f"{total_mov:,.0f}"), unsafe_allow_html=True)
with cols_kpi[1]:
    st.markdown(
        kpi_card(
            "Saldo Acumulado",
            f"{saldo_total:+,.0f}",
            positive=saldo_total > 0,
            danger=saldo_total < 0,
        ),
        unsafe_allow_html=True,
    )
with cols_kpi[2]:
    st.markdown(kpi_card("Admissoes", f"{admissoes_total:,.0f}"), unsafe_allow_html=True)
with cols_kpi[3]:
    st.markdown(kpi_card("Desligamentos", f"{deslig_total:,.0f}", danger=True), unsafe_allow_html=True)
with cols_kpi[4]:
    st.markdown(kpi_card("Salario Medio Admissao", f"R$ {salario_medio:,.0f}"), unsafe_allow_html=True)


# ============================================================
# ABAS
# ============================================================
tabs = st.tabs([
    "Visao Geral",
    "Analise Regional",
    "Analise Setorial",
    "Analise Salarial",
    "Demografia",
    "Forecasting",
    "Dados e Metodologia",
])

# ==============================================================
# ABA 1: VISAO GERAL
# ==============================================================
with tabs[0]:
    st.markdown("### Panorama do Mercado de Trabalho")

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(saldo_mensal_chart(df), use_container_width=True)
    with col2:
        st.plotly_chart(admissoes_desligamentos_chart(df), use_container_width=True)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.plotly_chart(saldo_acumulado_chart(df), use_container_width=True)

    # Insights
    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Insights Principais")

    melhor_mes = df.groupby("competencia")["saldomovimentacao"].sum()
    melhor = melhor_mes.idxmax()
    pior = melhor_mes.idxmin()

    insights = [
        f"Saldo acumulado no periodo: **{saldo_total:+,.0f}** empregos formais.",
        f"Melhor mes: **{melhor.strftime('%B/%Y')}** com saldo de {melhor_mes[melhor]:+,.0f}.",
        f"Pior mes: **{pior.strftime('%B/%Y')}** com saldo de {melhor_mes[pior]:+,.0f}.",
        f"Taxa de retencao (admissoes/total): **{admissoes_total/total_mov*100:.1f}%**.",
    ]
    for ins in insights:
        st.markdown(f"- {ins}")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    with st.expander("Como interpretar estes graficos?"):
        st.markdown("""
**Saldo Mensal:** Barras verdes indicam meses com mais admissoes que desligamentos (criacao liquida de empregos). Barras vermelhas indicam destruicao de postos.

**Admissoes vs Desligamentos:** Mostra o volume absoluto de cada tipo de movimentacao. A distancia entre as linhas representa o saldo.

**Saldo Acumulado:** Soma progressiva do saldo. Tendencia ascendente = mercado aquecido. Estagnacao = desaceleracao.
        """)


# ==============================================================
# ABA 2: ANALISE REGIONAL
# ==============================================================
with tabs[1]:
    st.markdown("### Dinamica Regional do Emprego")

    col1, col2 = st.columns([3, 2])
    with col1:
        st.plotly_chart(saldo_por_uf_chart(df), use_container_width=True)
    with col2:
        st.plotly_chart(saldo_por_regiao_chart(df), use_container_width=True)

    # Tabela de UFs
    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Ranking por Estado")
    uf_ranking = (
        df.groupby("uf_nome")
        .agg(
            saldo=("saldomovimentacao", "sum"),
            admissoes=("saldomovimentacao", lambda x: (x == 1).sum()),
            desligamentos=("saldomovimentacao", lambda x: (x == -1).sum()),
            salario_medio=("salario", "mean"),
        )
        .sort_values("saldo", ascending=False)
        .reset_index()
    )
    uf_ranking.columns = ["Estado", "Saldo", "Admissoes", "Desligamentos", "Salario Medio"]
    uf_ranking["Salario Medio"] = uf_ranking["Salario Medio"].apply(lambda x: f"R$ {x:,.0f}")
    st.dataframe(uf_ranking, use_container_width=True, hide_index=True)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    with st.expander("Como interpretar a analise regional?"):
        st.markdown("""
**Saldo por Estado:** Identifica quais UFs estao gerando mais empregos liquidos. SP lidera historicamente pelo volume economico.

**Distribuicao por Regiao:** Mostra a proporcao do saldo entre as 5 macrorregioes. Sudeste e Sul tendem a concentrar a maior parte.

**Ranking:** Tabela com o comparativo completo de cada estado, incluindo volume de admissoes e salario medio de contratacao.
        """)


# ==============================================================
# ABA 3: ANALISE SETORIAL
# ==============================================================
with tabs[2]:
    st.markdown("### Setores da Economia")

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(saldo_por_setor_chart(df), use_container_width=True)
    with col2:
        st.plotly_chart(evolucao_setor_chart(df), use_container_width=True)

    # Top Ocupacoes
    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Top Ocupacoes por Saldo")

    ocupacoes = (
        df.groupby("cbo2002ocupacao")["saldomovimentacao"]
        .sum()
        .sort_values(ascending=False)
        .head(15)
        .reset_index()
    )
    ocupacoes.columns = ["CBO", "Saldo"]
    ocupacoes["Ocupacao"] = ocupacoes["CBO"].map(CBO_NOMES).fillna("CBO " + ocupacoes["CBO"].astype(str))
    ocupacoes = ocupacoes[["Ocupacao", "CBO", "Saldo"]]
    st.dataframe(ocupacoes, use_container_width=True, hide_index=True)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    with st.expander("Como interpretar a analise setorial?"):
        st.markdown("""
**Saldo por Setor:** Identifica quais secoes da CNAE (Classificacao Nacional de Atividades Economicas) estao contratando ou demitindo mais.

**Evolucao dos Top Setores:** Mostra como os setores com maior saldo se comportaram ao longo dos meses. Linhas ascendentes indicam aceleracao.

**Top Ocupacoes:** Lista as 15 ocupacoes (CBO) com maior saldo. Utill para identificar quais profissoes estao em alta demanda.
        """)


# ==============================================================
# ABA 4: ANALISE SALARIAL
# ==============================================================
with tabs[3]:
    st.markdown("### Evolucao Salarial")

    st.plotly_chart(salario_medio_mensal_chart(df), use_container_width=True)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(salario_por_escolaridade_chart(df), use_container_width=True)
    with col2:
        st.plotly_chart(salario_por_setor_chart(df), use_container_width=True)

    # Distribuicao salarial
    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Distribuicao Salarial das Admissoes")

    adm = df[df["saldomovimentacao"] == 1]
    faixas = pd.cut(
        adm["salario"],
        bins=[0, 1412, 2000, 3000, 5000, 10000, 50000],
        labels=["Ate 1 SM", "1-2 SM", "2-3 SM", "3-5 SM", "5-10 SM", "10+ SM"],
    )
    dist = faixas.value_counts().sort_index().reset_index()
    dist.columns = ["Faixa", "Total"]
    dist["Percentual"] = (dist["Total"] / dist["Total"].sum() * 100).round(1)
    st.dataframe(dist, use_container_width=True, hide_index=True)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    with st.expander("Como interpretar a analise salarial?"):
        st.markdown("""
**Salario Medio Mensal:** Mostra a tendencia do salario medio de contratacao ao longo do periodo. Aumento pode indicar inflacao ou valorizacao profissional.

**Por Escolaridade:** Evidencia o premio salarial por nivel de instrucao. Superior Completo e Pos-Graduacao costumam ter medias significativamente maiores.

**Por Setor:** Compara a remuneracao media entre diferentes ramos da economia. Setores como Financeiro e TI tendem a pagar mais.

**Distribuicao por Faixa:** A maioria das contratacoes no Brasil ocorre nas faixas de 1-2 salarios minimos (SM = R$ 1.412 em 2025).
        """)


# ==============================================================
# ABA 5: DEMOGRAFIA
# ==============================================================
with tabs[4]:
    st.markdown("### Perfil Demografico das Contratacoes")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.plotly_chart(admissoes_por_sexo_chart(df), use_container_width=True)
    with col2:
        st.plotly_chart(admissoes_por_faixa_etaria_chart(df), use_container_width=True)
    with col3:
        st.plotly_chart(admissoes_por_raca_chart(df), use_container_width=True)

    # Gap salarial por genero
    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    st.markdown("### Gap Salarial por Genero")

    adm = df[df["saldomovimentacao"] == 1]
    gap = adm.groupby("sexo_nome")["salario"].agg(["mean", "median", "count"]).reset_index()
    gap.columns = ["Sexo", "Media", "Mediana", "Total Admissoes"]
    gap["Media"] = gap["Media"].apply(lambda x: f"R$ {x:,.0f}")
    gap["Mediana"] = gap["Mediana"].apply(lambda x: f"R$ {x:,.0f}")
    gap["Total Admissoes"] = gap["Total Admissoes"].apply(lambda x: f"{x:,.0f}")
    st.dataframe(gap, use_container_width=True, hide_index=True)

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
    with st.expander("Como interpretar a demografia?"):
        st.markdown("""
**Admissoes por Sexo:** Proporcao de homens vs. mulheres contratados. Discrepancias podem indicar concentracao setorial.

**Faixa Etaria:** A maioria das contratacoes ocorre entre 18-34 anos. Faixas mais altas podem indicar maturidade do mercado.

**Raca/Cor:** Distribuicao baseada na autodeclaracao. O comparativo com a populacao geral ajuda a identificar desigualdades.

**Gap Salarial:** Compara salarios medios e medianos entre generos. A diferenca indica o gap de remuneracao na contratacao.
        """)


# ==============================================================
# ABA 6: FORECASTING
# ==============================================================
with tabs[5]:
    st.markdown("### Previsao de Tendencia")

    if not PROPHET_AVAILABLE:
        st.info(
            "O modulo Prophet nao esta instalado. "
            "Instale com: pip install prophet"
        )
    else:
        with st.spinner("Treinando modelo de serie temporal..."):
            df_prophet = preparar_serie_temporal(df)
            periodos = st.slider(
                "Meses para prever:",
                min_value=1, max_value=12, value=6,
                help="Quantidade de meses futuros para projetar.",
            )
            model, forecast = treinar_prophet(df_prophet, periodos=periodos)

        if forecast is not None:
            metricas = metricas_forecast(df_prophet, forecast)

            cols_f = st.columns(3)
            with cols_f[0]:
                st.markdown(
                    kpi_card("Proximo Mes", metricas["proximo_mes"]),
                    unsafe_allow_html=True,
                )
            with cols_f[1]:
                st.markdown(
                    kpi_card(
                        "Saldo Previsto",
                        f"{metricas['saldo_previsto']:+,.0f}",
                        positive=metricas["saldo_previsto"] > 0,
                        danger=metricas["saldo_previsto"] < 0,
                    ),
                    unsafe_allow_html=True,
                )
            with cols_f[2]:
                st.markdown(
                    kpi_card("Tendencia", metricas["tendencia"]),
                    unsafe_allow_html=True,
                )

            st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
            st.plotly_chart(
                forecast_chart(df_prophet, forecast),
                use_container_width=True,
            )

            st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
            with st.expander("Como interpretar o forecasting?"):
                st.markdown(f"""
**Modelo utilizado:** Prophet (Meta), otimizado para series temporais com sazonalidade.

**Dados historicos (linha verde):** Representam o saldo mensal real observado nos {meses_disponiveis} meses do periodo.

**Previsao (linha azul tracejada):** Projecao do modelo para os proximos {periodos} meses, baseada nos padroes identificados.

**Intervalo de confianca (area azul):** Faixa de 95% de probabilidade. Quanto mais largo, maior a incerteza.

**Limitacao:** Com apenas 15 pontos historicos, o modelo captura tendencias gerais mas tem incerteza significativa. Em producao, usariamos anos de dados para maior confiabilidade.
                """)


# ==============================================================
# ABA 7: DADOS E METODOLOGIA
# ==============================================================
with tabs[6]:
    st.markdown("### Sobre os Dados")

    with st.expander("Fonte e Periodo", expanded=True):
        st.markdown("""
**Fonte:** Ministerio do Trabalho e Emprego (MTE) / PDET (Programa de Disseminacao das Estatisticas do Trabalho)

**Base:** Novo CAGED (Cadastro Geral de Empregados e Desempregados)

**Periodo:** Janeiro/2025 a Marco/2026

**Granularidade:** Microdados individuais (cada registro = 1 movimentacao de emprego formal CLT)

**Acesso:** ftp://ftp.mtps.gov.br/pdet/microdados/NOVO CAGED/
        """)

    with st.expander("Pipeline de Dados"):
        st.markdown("""
1. **Extracao:** Arquivos .txt mensais baixados do FTP oficial do MTE
2. **Limpeza:** Selecao de colunas relevantes, tratamento de tipos e encoding
3. **Enriquecimento:** Traducao de codigos (CBO, CNAE, UF) para nomes legiveis
4. **Armazenamento:** Consolidacao em formato Parquet (compressao ~80%)
5. **Visualizacao:** Dashboard interativo com Streamlit + Plotly
        """)

    with st.expander("Dicionario de Variaveis"):
        dicionario = pd.DataFrame({
            "Variavel": [
                "competenciamov", "uf", "regiao", "secao", "saldomovimentacao",
                "cbo2002ocupacao", "salario", "graudeinstrucao", "idade",
                "sexo", "racacor",
            ],
            "Descricao": [
                "Ano/Mes da movimentacao (YYYYMM)",
                "Codigo IBGE da Unidade da Federacao",
                "Macrorregiao (1=N, 2=NE, 3=SE, 4=S, 5=CO)",
                "Secao CNAE 2.0 (letra A-U)",
                "+1 = Admissao, -1 = Desligamento",
                "Codigo da ocupacao (Classificacao Brasileira de Ocupacoes)",
                "Salario contratual em R$",
                "Nivel de escolaridade (1-10)",
                "Idade do trabalhador",
                "1=Masculino, 3=Feminino",
                "Raca/Cor autodeclarada",
            ],
        })
        st.dataframe(dicionario, use_container_width=True, hide_index=True)

    with st.expander("Limitacoes"):
        st.markdown("""
- **Dados sujeitos a ajustes retroativos:** O MTE permite declaracoes fora do prazo, o que pode alterar valores de meses anteriores.
- **Snapshot mensal:** Os dados capturam apenas admissoes e desligamentos formais (CLT), nao incluindo informais ou MEIs.
- **Forecasting limitado:** Com apenas 15 pontos de serie historica, a previsao tem intervalo de confianca amplo.
- **Dados sinteticos (se aplicavel):** Se os dados reais nao estiverem disponiveis, o dashboard opera com registros gerados por distribuicoes estatisticas realistas.
        """)

    with st.expander("Tecnologias Utilizadas"):
        st.markdown("""
| Componente | Tecnologia |
|---|---|
| Linguagem | Python 3.12 |
| Processamento | Pandas, PyArrow (Parquet) |
| Visualizacao | Plotly, Streamlit |
| Forecasting | Prophet (Meta) |
| Tema Visual | Cyber Emerald (Custom CSS) |
        """)
