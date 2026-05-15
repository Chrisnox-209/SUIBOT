"""
Graphiques Plotly pour le dashboard de trading.
Chandeliers, EMA, signaux, courbe d'équité - style dark mode premium.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app.core.constants import (
    COLOR_DANGER,
    COLOR_PRIMARY,
    COLOR_SUCCESS,
    COLOR_WARNING,
)


# ─── Thème graphique global ──────────────────────────────────────
DARK_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(17,24,39,0.8)",
    font=dict(family="Inter, sans-serif", color="#E2E8F0", size=12),
    xaxis=dict(
        gridcolor="rgba(148,163,184,0.1)",
        showgrid=True,
        zeroline=False,
        linecolor="rgba(148,163,184,0.2)",
    ),
    yaxis=dict(
        gridcolor="rgba(148,163,184,0.1)",
        showgrid=True,
        zeroline=False,
        linecolor="rgba(148,163,184,0.2)",
    ),
    margin=dict(l=10, r=10, t=30, b=10),
)


def create_candlestick_chart(
    df: pd.DataFrame,
    ema_period: int = 50,
    trades: list[dict] | None = None,
    active_position: dict | None = None,
    height: int = 500,
) -> go.Figure:
    """
    Crée le graphique principal en chandeliers.

    Affiche :
    - Bougies OHLCV colorées
    - EMA 50 (ligne bleue)
    - Points d'entrée (triangles verts)
    - Points de sortie (triangles rouges)
    - Niveaux SL/TP de la position active

    Args:
        df: DataFrame OHLCV avec indicateurs
        ema_period: Période de l'EMA
        trades: Historique des trades clôturés
        active_position: Position ouverte actuelle
        height: Hauteur du graphique en pixels

    Returns:
        Figure Plotly
    """
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="Chargement des données...",
            xref="paper", yref="paper",
            x=0.5, y=0.5,
            showarrow=False,
            font=dict(size=16, color="#94A3B8"),
        )
        fig.update_layout(**DARK_LAYOUT, height=height)
        return fig

    # ─── Sous-graphiques (chandeliers + volume) ───────────────────
    fig = make_subplots(
        rows=2, cols=1,
        row_heights=[0.75, 0.25],
        shared_xaxes=True,
        vertical_spacing=0.02,
        subplot_titles=("", "Volume"),
    )

    # Limiter aux N dernières bougies pour la performance
    display_df = df.tail(150)

    # ─── Chandeliers ─────────────────────────────────────────────
    fig.add_trace(
        go.Candlestick(
            x=display_df.index,
            open=display_df["open"],
            high=display_df["high"],
            low=display_df["low"],
            close=display_df["close"],
            name="SUI/USDT",
            increasing=dict(
                line=dict(color=COLOR_SUCCESS, width=1),
                fillcolor=COLOR_SUCCESS,
            ),
            decreasing=dict(
                line=dict(color=COLOR_DANGER, width=1),
                fillcolor=COLOR_DANGER,
            ),
            showlegend=False,
        ),
        row=1, col=1,
    )

    # ─── EMA ──────────────────────────────────────────────────────
    ema_col = f"ema_{ema_period}"
    if ema_col in display_df.columns:
        fig.add_trace(
            go.Scatter(
                x=display_df.index,
                y=display_df[ema_col],
                name=f"EMA {ema_period}",
                line=dict(color=COLOR_PRIMARY, width=2),
                mode="lines",
            ),
            row=1, col=1,
        )

    # ─── Trades clôturés ─────────────────────────────────────────
    if trades:
        for trade in trades[-20:]:  # Derniers 20 trades
            try:
                entry_time = pd.to_datetime(trade.get("entry_time"))
                exit_time = pd.to_datetime(trade.get("exit_time"))
                is_win = (trade.get("pnl", 0) or 0) > 0

                # Point d'entrée (triangle haut)
                fig.add_trace(
                    go.Scatter(
                        x=[entry_time],
                        y=[trade.get("entry_price", 0)],
                        mode="markers",
                        marker=dict(
                            symbol="triangle-up",
                            size=12,
                            color=COLOR_SUCCESS,
                            line=dict(color="white", width=1),
                        ),
                        name="Entrée" if trade == trades[-1] else "",
                        showlegend=(trade == trades[-1]),
                        hovertext=f"Entrée @ {trade.get('entry_price', 0):.4f}",
                    ),
                    row=1, col=1,
                )

                # Point de sortie (triangle bas)
                if exit_time and trade.get("exit_price"):
                    fig.add_trace(
                        go.Scatter(
                            x=[exit_time],
                            y=[trade.get("exit_price", 0)],
                            mode="markers",
                            marker=dict(
                                symbol="triangle-down",
                                size=12,
                                color=COLOR_SUCCESS if is_win else COLOR_DANGER,
                                line=dict(color="white", width=1),
                            ),
                            name="Sortie" if trade == trades[-1] else "",
                            showlegend=(trade == trades[-1]),
                            hovertext=(
                                f"Sortie @ {trade.get('exit_price', 0):.4f} | "
                                f"PnL: {trade.get('pnl', 0):.2f} USDT"
                            ),
                        ),
                        row=1, col=1,
                    )
            except Exception:
                pass

    # ─── Position active (SL/TP) ──────────────────────────────────
    if active_position:
        sl_price = active_position.get("stop_loss_price", 0)
        tp_price = active_position.get("take_profit_price", 0)
        entry_price = active_position.get("entry_price", 0)

        if sl_price > 0:
            fig.add_hline(
                y=sl_price,
                line=dict(color=COLOR_DANGER, width=1.5, dash="dash"),
                annotation_text=f"SL: {sl_price:.4f}",
                annotation_font=dict(color=COLOR_DANGER, size=11),
                row=1, col=1,
            )

        if tp_price > 0:
            fig.add_hline(
                y=tp_price,
                line=dict(color=COLOR_SUCCESS, width=1.5, dash="dash"),
                annotation_text=f"TP: {tp_price:.4f}",
                annotation_font=dict(color=COLOR_SUCCESS, size=11),
                row=1, col=1,
            )

        if entry_price > 0:
            fig.add_hline(
                y=entry_price,
                line=dict(color=COLOR_WARNING, width=1.5, dash="dot"),
                annotation_text=f"Entrée: {entry_price:.4f}",
                annotation_font=dict(color=COLOR_WARNING, size=11),
                row=1, col=1,
            )

    # ─── Volume ──────────────────────────────────────────────────
    volume_colors = [
        COLOR_SUCCESS if c >= o else COLOR_DANGER
        for c, o in zip(display_df["close"], display_df["open"])
    ]

    fig.add_trace(
        go.Bar(
            x=display_df.index,
            y=display_df["volume"],
            name="Volume",
            marker=dict(color=volume_colors, opacity=0.7),
            showlegend=False,
        ),
        row=2, col=1,
    )

    # Volume SMA
    if "volume_sma" in display_df.columns:
        fig.add_trace(
            go.Scatter(
                x=display_df.index,
                y=display_df["volume_sma"],
                name="Vol. Moyen",
                line=dict(color=COLOR_WARNING, width=1.5),
                mode="lines",
            ),
            row=2, col=1,
        )

    # ─── Layout ──────────────────────────────────────────────────
    layout = dict(
        **DARK_LAYOUT,
        height=height,
        title=dict(
            text="SUI/USDT - 15m",
            font=dict(size=16, color="#E2E8F0"),
            x=0.02,
        ),
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0,
            bgcolor="rgba(17,24,39,0.9)",
            bordercolor="rgba(148,163,184,0.2)",
            borderwidth=1,
        ),
    )

    fig.update_layout(**layout)

    # Sous-titre volume
    fig.update_yaxes(
        title_text="Prix (USDT)",
        title_font=dict(size=11, color="#94A3B8"),
        row=1, col=1,
    )
    fig.update_yaxes(
        title_text="Volume",
        title_font=dict(size=11, color="#94A3B8"),
        row=2, col=1,
    )

    return fig


def create_equity_chart(
    equity_curve: list[float],
    timestamps: list[str] | None = None,
    initial_balance: float = 100.0,
    height: int = 300,
) -> go.Figure:
    """
    Crée la courbe d'équité du portefeuille.

    Args:
        equity_curve: Liste des valeurs du portefeuille dans le temps
        timestamps: Liste optionnelle de timestamps
        initial_balance: Capital initial (pour ligne de référence)
        height: Hauteur du graphique

    Returns:
        Figure Plotly avec courbe d'équité
    """
    if not equity_curve:
        fig = go.Figure()
        fig.add_annotation(
            text="Aucune donnée d'équité disponible",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font=dict(size=14, color="#94A3B8"),
        )
        fig.update_layout(**DARK_LAYOUT, height=height)
        return fig

    x_values = timestamps if timestamps else list(range(len(equity_curve)))
    is_profitable = equity_curve[-1] >= initial_balance
    curve_color = COLOR_SUCCESS if is_profitable else COLOR_DANGER
    fill_color = (
        "rgba(0,200,150,0.1)" if is_profitable else "rgba(255,69,96,0.1)"
    )

    fig = go.Figure()

    # Zone colorée
    fig.add_trace(
        go.Scatter(
            x=x_values,
            y=equity_curve,
            name="Équité",
            line=dict(color=curve_color, width=2.5),
            fill="tozeroy",
            fillcolor=fill_color,
            mode="lines",
            hovertemplate="%{y:.2f} USDT<extra></extra>",
        )
    )

    # Ligne de référence (capital initial)
    fig.add_hline(
        y=initial_balance,
        line=dict(color="#94A3B8", width=1, dash="dash"),
        annotation_text=f"Départ: {initial_balance:.0f} USDT",
        annotation_font=dict(color="#94A3B8", size=10),
    )

    layout = dict(
        **DARK_LAYOUT,
        height=height,
        title=dict(
            text="Courbe d'équité",
            font=dict(size=14, color="#E2E8F0"),
            x=0.02,
        ),
        showlegend=False,
    )

    fig.update_layout(**layout)
    fig.update_yaxes(title_text="Valeur (USDT)", title_font=dict(size=11, color="#94A3B8"))

    return fig


def create_backtest_chart(result) -> go.Figure:
    """
    Crée le graphique d'équité pour les résultats de backtest.

    Args:
        result: BacktestResult contenant equity_curve et trades

    Returns:
        Figure Plotly
    """
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=[
            "Courbe d'équité",
            "Distribution des trades",
            "PnL par trade",
            "Répartition Gain/Perte",
        ],
        specs=[
            [{"type": "xy"}, {"type": "xy"}],
            [{"type": "xy"}, {"type": "domain"}]
        ],
        vertical_spacing=0.12,
        horizontal_spacing=0.08,
    )

    # ─── Courbe d'équité ─────────────────────────────────────────
    is_profitable = result.final_balance >= result.initial_balance
    curve_color = COLOR_SUCCESS if is_profitable else COLOR_DANGER

    fig.add_trace(
        go.Scatter(
            y=result.equity_curve,
            name="Équité",
            line=dict(color=curve_color, width=2),
            fill="tozeroy",
            fillcolor=f"rgba(0,200,150,0.1)" if is_profitable else "rgba(255,69,96,0.1)",
        ),
        row=1, col=1,
    )

    # ─── PnL par trade ───────────────────────────────────────────
    if result.trades:
        pnls = [t.get("net_pnl", 0) for t in result.trades]
        colors = [COLOR_SUCCESS if p > 0 else COLOR_DANGER for p in pnls]

        fig.add_trace(
            go.Bar(
                y=pnls,
                name="PnL/Trade",
                marker=dict(color=colors, opacity=0.8),
            ),
            row=2, col=1,
        )

        # ─── Distribution ─────────────────────────────────────────
        fig.add_trace(
            go.Histogram(
                x=pnls,
                name="Distribution",
                marker=dict(color=COLOR_PRIMARY, opacity=0.7),
                nbinsx=15,
            ),
            row=1, col=2,
        )

        # ─── Pie chart Gain/Perte ─────────────────────────────────
        fig.add_trace(
            go.Pie(
                labels=["Gagnants", "Perdants"],
                values=[result.winning_trades, result.losing_trades],
                marker=dict(colors=[COLOR_SUCCESS, COLOR_DANGER]),
                hole=0.4,
                textinfo="label+percent",
            ),
            row=2, col=2,
        )

    layout = dict(
        **DARK_LAYOUT,
        height=600,
        title=dict(
            text=f"Résultats Backtest | {result.symbol} | {result.days} jours",
            font=dict(size=16, color="#E2E8F0"),
            x=0.5, xanchor="center",
        ),
        showlegend=False,
    )

    fig.update_layout(**layout)
    return fig
