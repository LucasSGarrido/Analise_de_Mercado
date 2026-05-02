"""
Modulo de Forecasting (Serie Temporal) para previsao de saldo de empregos.

Utiliza Prophet (Meta) para prever o saldo de empregos
nos proximos meses com base na serie historica de 2025-2026.
"""

import pandas as pd
import plotly.graph_objects as go

try:
    from prophet import Prophet
    PROPHET_AVAILABLE = True
except ImportError:
    PROPHET_AVAILABLE = False


EMERALD = "#00F5A0"
CORAL = "#FF6B6B"
CYAN = "#00D4FF"
TEXT = "#E6EDF3"
GRID = "#1C2333"


def preparar_serie_temporal(df: pd.DataFrame) -> pd.DataFrame:
    """Prepara o DataFrame para o Prophet.

    Prophet exige colunas 'ds' (data) e 'y' (valor).

    Args:
        df: DataFrame com coluna 'competencia' e 'saldomovimentacao'

    Returns:
        DataFrame no formato do Prophet
    """
    saldo = (
        df.groupby("competencia")["saldomovimentacao"]
        .sum()
        .reset_index()
    )
    saldo.columns = ["ds", "y"]
    saldo = saldo.sort_values("ds").reset_index(drop=True)
    return saldo


def treinar_prophet(df_prophet: pd.DataFrame, periodos: int = 6) -> tuple:
    """Treina o modelo Prophet e gera previsoes.

    Args:
        df_prophet: DataFrame com colunas 'ds' e 'y'
        periodos: Numero de meses futuros para prever

    Returns:
        Tupla (modelo, forecast_dataframe)
    """
    if not PROPHET_AVAILABLE:
        return None, None

    model = Prophet(
        yearly_seasonality=True,
        weekly_seasonality=False,
        daily_seasonality=False,
        changepoint_prior_scale=0.1,
    )
    model.fit(df_prophet)

    future = model.make_future_dataframe(periods=periodos, freq="MS")
    forecast = model.predict(future)

    return model, forecast


def forecast_chart(
    df_prophet: pd.DataFrame,
    forecast: pd.DataFrame,
    title: str = "Previsao de Saldo de Empregos",
) -> go.Figure:
    """Grafico de serie temporal com previsao.

    Args:
        df_prophet: Dados historicos (ds, y)
        forecast: Resultado do Prophet (ds, yhat, yhat_lower, yhat_upper)
        title: Titulo do grafico

    Returns:
        Figure Plotly
    """
    fig = go.Figure()

    # Dados historicos
    fig.add_trace(go.Scatter(
        x=df_prophet["ds"],
        y=df_prophet["y"],
        name="Dados Reais",
        mode="lines+markers",
        line=dict(color=EMERALD, width=3),
        marker=dict(size=8),
    ))

    # Previsao
    future_mask = forecast["ds"] > df_prophet["ds"].max()
    future_data = forecast[future_mask]

    fig.add_trace(go.Scatter(
        x=future_data["ds"],
        y=future_data["yhat"],
        name="Previsao",
        mode="lines+markers",
        line=dict(color=CYAN, width=3, dash="dash"),
        marker=dict(size=8, symbol="diamond"),
    ))

    # Intervalo de confianca
    fig.add_trace(go.Scatter(
        x=pd.concat([future_data["ds"], future_data["ds"][::-1]]),
        y=pd.concat([future_data["yhat_upper"], future_data["yhat_lower"][::-1]]),
        fill="toself",
        fillcolor="rgba(0, 212, 255, 0.1)",
        line=dict(color="rgba(0,0,0,0)"),
        name="Intervalo 95%",
        showlegend=True,
    ))

    # Linha de referencia zero
    fig.add_hline(
        y=0, line_dash="dot",
        line_color="rgba(255,255,255,0.3)",
        annotation_text="Saldo Neutro",
        annotation_font_color=TEXT,
    )

    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color=TEXT)),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT, size=12),
        height=450,
        margin=dict(l=40, r=20, t=50, b=40),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT)),
        xaxis=dict(gridcolor=GRID, zerolinecolor=GRID, title="Mes"),
        yaxis=dict(gridcolor=GRID, zerolinecolor=GRID, title="Saldo de Empregos"),
    )
    return fig


def metricas_forecast(df_prophet: pd.DataFrame, forecast: pd.DataFrame) -> dict:
    """Calcula metricas do forecast para exibicao no dashboard.

    Args:
        df_prophet: Dados historicos
        forecast: Previsao do Prophet

    Returns:
        Dicionario com metricas resumidas
    """
    future_mask = forecast["ds"] > df_prophet["ds"].max()
    future_data = forecast[future_mask]

    if future_data.empty:
        return {
            "proximo_mes": "N/A",
            "saldo_previsto": 0,
            "tendencia": "Indefinida",
            "intervalo_inferior": 0,
            "intervalo_superior": 0,
        }

    prox = future_data.iloc[0]
    ultimo_real = df_prophet["y"].iloc[-1]

    tendencia = "Alta" if prox["yhat"] > ultimo_real else "Queda"

    return {
        "proximo_mes": prox["ds"].strftime("%B/%Y"),
        "saldo_previsto": int(prox["yhat"]),
        "tendencia": tendencia,
        "intervalo_inferior": int(prox["yhat_lower"]),
        "intervalo_superior": int(prox["yhat_upper"]),
    }
