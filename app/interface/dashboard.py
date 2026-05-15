"""
Dashboard principal - assemblage de toutes les sections de l'interface.
Coordonne les onglets : Trading, Backtesting, Historique, Glossaire, Logs.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import streamlit as st

from app.core.logger import get_log_buffer
from app.core.utils import format_pct, format_usdt
from app.educational.glossary import GLOSSARY, get_categories
from app.educational.warnings import PSYCHOLOGIE_TIPS
from app.interface.charts import (
    create_backtest_chart,
    create_candlestick_chart,
    create_equity_chart,
)
from app.interface.components import (
    log_entry_html,
    metric_card,
    position_card,
    risk_calculator_display,
    signal_card,
    status_badge,
    trades_table,
)

if TYPE_CHECKING:
    from app.trading.bot import TradingBot
    from app.trading.strategy import Backtester
    from app.data.market_data import MarketData
    from app.data.database import Database
    from app.core.config import Settings


def render_dashboard(
    bot: "TradingBot",
    market_data: "MarketData",
    db: "Database",
    settings: "Settings",
    backtester: "Backtester",
) -> None:
    """
    Render le dashboard complet.

    Args:
        bot: Instance du bot de trading
        market_data: Interface données de marché
        db: Base de données
        settings: Configuration active
        backtester: Moteur de backtest
    """

    # ─── Onglets principaux ───────────────────────────────────────
    tab_trading, tab_backtest, tab_history, tab_education, tab_logs = st.tabs([
        "📊 Trading Live",
        "🔬 Backtesting",
        "📜 Historique",
        "📚 Éducation",
        "🖥️ Logs",
    ])

    # ══════════════════════════════════════════════════════════════
    # TAB 1 : TRADING LIVE
    # ══════════════════════════════════════════════════════════════
    with tab_trading:
        _render_trading_tab(bot, market_data, db, settings)

    # ══════════════════════════════════════════════════════════════
    # TAB 2 : BACKTESTING
    # ══════════════════════════════════════════════════════════════
    with tab_backtest:
        _render_backtest_tab(backtester, db, settings)

    # ══════════════════════════════════════════════════════════════
    # TAB 3 : HISTORIQUE DES TRADES
    # ══════════════════════════════════════════════════════════════
    with tab_history:
        _render_history_tab(db, settings)

    # ══════════════════════════════════════════════════════════════
    # TAB 4 : ÉDUCATION
    # ══════════════════════════════════════════════════════════════
    with tab_education:
        _render_education_tab()

    # ══════════════════════════════════════════════════════════════
    # TAB 5 : LOGS
    # ══════════════════════════════════════════════════════════════
    with tab_logs:
        _render_logs_tab()


def _render_trading_tab(bot, market_data, db, settings):
    """Onglet de trading principal."""

    status = bot.get_status()
    portfolio = status.get("portfolio", {})
    current_price = status.get("last_price", 0)
    mode = settings.trading_mode.value

    # ─── Barre de statut ─────────────────────────────────────────
    col_state, col_mode, col_price, col_update = st.columns([2, 1, 2, 2])

    with col_state:
        state_str = status.get("state", "STOPPED")
        st.markdown(
            f"**Statut :** {status_badge(state_str)}",
            unsafe_allow_html=True,
        )

    with col_mode:
        st.markdown(
            f"**Mode :** {status_badge(mode)}",
            unsafe_allow_html=True,
        )

    with col_price:
        if current_price > 0:
            st.markdown(f"**SUI :** `{current_price:.4f} USDT`")
        else:
            st.markdown("**SUI :** *Chargement...*")

    with col_update:
        last_update = status.get("last_update")
        if last_update:
            st.markdown(f"**Dernière MAJ :** `{last_update[11:19]} UTC`")

    st.divider()

    # ─── Métriques portefeuille ──────────────────────────────────
    col1, col2, col3, col4, col5 = st.columns(5)

    total_val = portfolio.get("total_value", portfolio.get("balance", 0))
    initial = portfolio.get("initial_balance", settings.paper_initial_balance)
    roi = portfolio.get("roi_pct", 0)
    daily_pnl = db.get_daily_pnl(mode=mode)
    drawdown = portfolio.get("drawdown_pct", 0)
    winrate = portfolio.get("winrate_pct", 0)

    with col1:
        metric_card(
            "Portefeuille",
            format_usdt(total_val),
            delta=format_pct(roi) + " ROI",
            delta_positive=roi >= 0,
            help_text="Valeur totale du portefeuille en USDT",
            icon="💰",
        )

    with col2:
        metric_card(
            "PnL du jour",
            format_usdt(daily_pnl),
            delta_positive=daily_pnl >= 0,
            help_text="Profit/Perte réalisé aujourd'hui",
            icon="📅",
        )

    with col3:
        metric_card(
            "ROI Total",
            format_pct(roi),
            delta_positive=roi >= 0,
            help_text="Retour sur investissement depuis le début",
            icon="📈",
        )

    with col4:
        metric_card(
            "Drawdown",
            format_pct(-drawdown, with_sign=False),
            delta_positive=drawdown < 10,
            help_text="Perte depuis le pic du portefeuille. Si > 10%, le bot s'arrête.",
            icon="📉",
        )

    with col5:
        total_trades = portfolio.get("total_trades", 0)
        metric_card(
            "Winrate",
            format_pct(winrate, with_sign=False),
            delta=f"{total_trades} trades",
            delta_positive=winrate >= 50,
            help_text="Pourcentage de trades gagnants",
            icon="🎯",
        )

    st.divider()

    # ─── Graphique principal + Position ──────────────────────────
    col_chart, col_position = st.columns([3, 1])

    with col_chart:
        try:
            df = market_data.get_ohlcv(settings.symbol, settings.timeframe, limit=150)
            from app.data.indicators import Indicators
            df = Indicators.add_all(df, ema_period=settings.ema_period)

            trades_history = db.get_trades(mode=mode, status="CLOSED", limit=20)
            active_pos = portfolio.get("position")

            fig = create_candlestick_chart(
                df=df,
                ema_period=settings.ema_period,
                trades=trades_history,
                active_position=active_pos,
                height=480,
            )
            st.plotly_chart(fig, use_container_width=True, key="main_chart")

        except Exception as e:
            st.error(f"Erreur graphique : {str(e)}")
            st.info("Vérifiez votre connexion internet et rechargez la page.")

    with col_position:
        # ─── Dernière bougie analysée ─────────────────────────────
        st.markdown("**Analyse bougie**")
        last_signal = status.get("last_signal")
        if last_signal:
            signal_card(
                signal_type=last_signal.get("type", "NONE"),
                confidence=last_signal.get("confidence", 0),
                reasons=last_signal.get("reasons", []),
            )
        else:
            st.info("🔍 Pas encore de signal analysé")

        st.markdown("**Position Active**")
        position_card(
            position=portfolio.get("position"),
            current_price=current_price,
        )

    # ─── Courbe d'équité ─────────────────────────────────────────
    equity_data = db.get_equity_history(mode=mode, limit=200)
    if equity_data:
        equity_values = [e["balance"] for e in equity_data]
        equity_times = [e["timestamp"][:16] for e in equity_data]
        fig_equity = create_equity_chart(
            equity_curve=equity_values,
            timestamps=equity_times,
            initial_balance=initial,
            height=250,
        )
        st.plotly_chart(fig_equity, use_container_width=True, key="equity_chart")

    # ─── Calculateur de risque ────────────────────────────────────
    st.divider()
    with st.expander("📐 Calculateur de Risque (cliquez pour afficher)", expanded=False):
        balance = portfolio.get("balance", initial)
        if current_price > 0 and balance > 0:
            from app.trading.risk_management import RiskManager
            rm = RiskManager(settings, None)  # type: ignore
            risk_summary = rm.get_risk_summary(balance, current_price)
            risk_calculator_display(risk_summary)
        else:
            st.info("En attente du prix marché...")


def _render_backtest_tab(backtester, db, settings):
    """Onglet de backtesting."""
    st.markdown("### 🔬 Backtesting de la Stratégie")
    st.markdown(
        """
        Testez votre stratégie sur des données historiques réelles.
        Les résultats vous donnent une idée des performances passées,
        mais ne garantissent pas les performances futures.
        """
    )

    # Configuration par défaut si non présente en session state
    def get_bt_val(key, default):
        full_key = f"bt_{key}"
        if full_key not in st.session_state:
            st.session_state[full_key] = default
        return st.session_state[full_key]

    # --- GESTION DES PROFILS ---
    with st.expander("📂 Gestion des Profils de Paramètres", expanded=False):
        col_p1, col_p2 = st.columns([2, 1])
        profiles = db.get_profiles()
        profile_names = [p["name"] for p in profiles]
        selected_profile = col_p1.selectbox("Charger un profil existant", ["--- Choisir ---"] + profile_names)
        
        if selected_profile != "--- Choisir ---":
            if col_p1.button("📥 Appliquer le profil"):
                profile_data = next(p for p in profiles if p["name"] == selected_profile)
                for k, v in profile_data["params"].items():
                    st.session_state[f"bt_{k}"] = v
                st.success(f"✅ Profil '{selected_profile}' appliqué !")
                st.rerun()
                
            if col_p1.button("🗑️ Supprimer ce profil"):
                db.delete_profile(selected_profile)
                st.rerun()

        new_profile_name = col_p2.text_input("Nom du nouveau profil", placeholder="Ex: Scalping")
        if col_p2.button("💾 Sauvegarder Config Actuelle"):
            if new_profile_name:
                current_params = {k.replace("bt_", ""): v for k, v in st.session_state.items() if k.startswith("bt_") and not k.endswith("_clicked")}
                db.save_profile(new_profile_name, current_params)
                st.success(f"✅ Profil '{new_profile_name}' sauvegardé !")
                st.rerun()

    # ─── Paramètres de base du backtest ─────────────────────────
    col1, col2 = st.columns(2)
    with col1:
        days = st.selectbox(
            "Période d'historique",
            options=[7, 14, 30, 60, 90],
            index=[7, 14, 30, 60, 90].index(get_bt_val("days", 30)),
            format_func=lambda x: f"{x} jours",
            help="Plus la période est longue, plus le résultat est statistiquement significatif.",
        )
        st.session_state["bt_days"] = days
    with col2:
        initial_balance = st.number_input(
            "Capital initial (USDT)",
            min_value=10.0,
            max_value=100000.0,
            value=get_bt_val("balance", 100.0),
        )
        st.session_state["bt_balance"] = initial_balance
    
    bt_agressivity = st.slider(
        "🚀 Agressivité (Fréquence des trades)",
        0, 100, get_bt_val("agressivity", 20),
        help="Plus l'agressivité est haute, plus le bot acceptera des setups imparfaits. 0 = Ultra Prudent, 100 = Sniper Fou."
    )
    st.session_state["bt_agressivity"] = bt_agressivity

    # ─── Paramètres Avancés (Expanders) ─────────────────────────
    with st.expander("📈 1. Filtres de Tendance", expanded=False):
        col_t1, col_t2 = st.columns(2)
        bt_ema_fast = col_t1.slider("EMA Fast (Rapide)", 5, 100, get_bt_val("ema_fast", 20), 1)
        st.session_state["bt_ema_fast"] = bt_ema_fast
        bt_ema_slow = col_t2.slider("EMA Slow (Lente)", 10, 300, get_bt_val("ema_slow", 50), 1, help="Trend OK si EMA Fast > EMA Slow")
        st.session_state["bt_ema_slow"] = bt_ema_slow

    with st.expander("📊 2. Régime TREND (Avancé)", expanded=False):
        col_ta1, col_ta2 = st.columns(2)
        bt_trend_adx_min = col_ta1.slider("TREND ADX Min", 10, 50, get_bt_val("trend_adx_min", 22), 1)
        st.session_state["bt_trend_adx_min"] = bt_trend_adx_min
        bt_trend_slope = col_ta1.number_input("Pente EMA Min", 0.0, 1.0, get_bt_val("trend_ema_slope_min", 0.02), 0.01)
        st.session_state["bt_trend_ema_slope_min"] = bt_trend_slope
        bt_trend_buffer = col_ta2.number_input("Pullback Buffer", 1.0, 1.1, get_bt_val("trend_pullback_buffer", 1.003), 0.001)
        st.session_state["bt_trend_pullback_buffer"] = bt_trend_buffer
        bt_trend_score = col_ta2.slider("Trend Score Min", 0, 50, get_bt_val("trend_min_score", 12), 1)
        st.session_state["bt_trend_min_score"] = bt_trend_score
        
        col_ta3, col_ta4 = st.columns(2)
        bt_trend_sl_f = col_ta3.number_input("Trend SL Multiplier Factor", 0.1, 2.0, get_bt_val("trend_sl_factor", 1.0), 0.05)
        st.session_state["bt_trend_sl_factor"] = bt_trend_sl_f
        bt_trend_rr_f = col_ta4.number_input("Trend RR Factor", 0.1, 2.0, get_bt_val("trend_rr_factor", 1.0), 0.05)
        st.session_state["bt_trend_rr_factor"] = bt_trend_rr_f

    with st.expander("⚪ 3. Régime RANGE (Avancé)", expanded=False):
        col_ra1, col_ra2 = st.columns(2)
        bt_range_adx_max = col_ra1.slider("RANGE ADX Max", 5, 30, get_bt_val("range_adx_max", 14), 1)
        st.session_state["bt_range_adx_max"] = bt_range_adx_max
        bt_range_rsi_buy = col_ra1.slider("RSI Buy Level", 10, 50, get_bt_val("range_rsi_buy", 32), 1)
        st.session_state["bt_range_rsi_buy"] = bt_range_rsi_buy
        bt_range_rsi_sell = col_ra2.slider("RSI Exit Level", 50, 90, get_bt_val("range_rsi_sell", 68), 1)
        st.session_state["bt_range_rsi_sell"] = bt_range_rsi_sell
        bt_range_rej = col_ra2.number_input("Min Rejection Size", 0.0, 2.0, get_bt_val("range_rejection_min", 0.35), 0.05)
        st.session_state["bt_range_rejection_min"] = bt_range_rej
        
        col_ra3, col_ra4 = st.columns(2)
        bt_range_score = col_ra3.slider("Range Score Min", 0, 50, get_bt_val("range_min_score", 8), 1)
        st.session_state["bt_range_min_score"] = bt_range_score
        bt_range_sl_f = col_ra3.number_input("Range SL Multiplier Factor", 0.1, 2.0, get_bt_val("range_sl_factor", 0.75), 0.05)
        st.session_state["bt_range_sl_factor"] = bt_range_sl_f
        bt_range_rr_f = col_ra4.number_input("Range RR Factor", 0.1, 2.0, get_bt_val("range_rr_factor", 0.75), 0.05)
        st.session_state["bt_range_rr_factor"] = bt_range_rr_f

    with st.expander("⛔ 4. Zone NO_TRADE / Chaos", expanded=False):
        col_c1, col_c2 = st.columns(2)
        bt_nt_adx_low = col_c1.slider("NoTrade ADX Low", 10, 25, get_bt_val("no_trade_adx_low", 15), 1)
        st.session_state["bt_no_trade_adx_low"] = bt_nt_adx_low
        bt_nt_adx_high = col_c1.slider("NoTrade ADX High", 15, 35, get_bt_val("no_trade_adx_high", 20), 1)
        st.session_state["bt_no_trade_adx_high"] = bt_nt_adx_high
        bt_chaos_atr = col_c2.number_input("Chaos ATR Max %", 0.5, 10.0, get_bt_val("chaos_atr_max", 2.8), 0.1)
        st.session_state["bt_chaos_atr_max"] = bt_chaos_atr

    with st.expander("📊 5. Filtres de Volatilité (ATR)", expanded=False):
        col_v1, col_v2 = st.columns(2)
        bt_min_atr = col_v1.slider("ATR Min %", 0.01, 2.00, get_bt_val("min_atr", 0.40), 0.01, help="Évite les ranges plats")
        st.session_state["bt_min_atr"] = bt_min_atr
        
        bt_max_atr = col_v2.slider("ATR Max %", 0.01, 10.00, get_bt_val("max_atr", 3.00), 0.01, help="Évite les zones de turbulences extrêmes (News)")
        st.session_state["bt_max_atr"] = bt_max_atr

    with st.expander("🎯 3. Risk / Reward System", expanded=False):
        col_r1, col_r2, col_r3, col_r4 = st.columns(4)
        bt_risk = col_r1.number_input("Risque/trade (%)", 0.01, 10.00, get_bt_val("risk_pct", 1.00), 0.01)
        st.session_state["bt_risk_pct"] = bt_risk
        
        bt_use_atr_sl = col_r2.checkbox("SL basé sur ATR", value=get_bt_val("use_atr_sl", True))
        st.session_state["bt_use_atr_sl"] = bt_use_atr_sl
        
        bt_sl_mult = col_r2.number_input("SL Multiplier", 0.5, 5.0, get_bt_val("sl_atr_mult", 1.5), 0.1, disabled=not bt_use_atr_sl)
        st.session_state["bt_sl_atr_mult"] = bt_sl_mult
        
        bt_use_rr = col_r3.checkbox("TP basé sur RR", value=get_bt_val("use_rr", True))
        st.session_state["bt_use_rr"] = bt_use_rr
        
        bt_rr = col_r3.number_input("Reward Ratio (RR)", 1.0, 5.0, get_bt_val("rr_ratio", 2.0), 0.1, disabled=not bt_use_rr)
        st.session_state["bt_rr_ratio"] = bt_rr
        
        bt_sl_fixed = col_r4.number_input("SL Fixe (%)", 0.5, 10.0, get_bt_val("sl_pct", 2.0), 0.1, disabled=bt_use_atr_sl)
        st.session_state["bt_sl_pct"] = bt_sl_fixed
        
        bt_tp_fixed = col_r4.number_input("TP Fixe (%)", 0.5, 20.0, get_bt_val("tp_pct", 4.0), 0.1, disabled=bt_use_rr)
        st.session_state["bt_tp_pct"] = bt_tp_fixed

    with st.expander("🧠 6. Protection & Cooldowns", expanded=False):
        col_n1, col_n2, col_n3 = st.columns(3)
        bt_max_loss_trend = col_n1.number_input("Max Trend Losses", 1, 10, get_bt_val("max_trend_losses", 4), 1)
        st.session_state["bt_max_trend_losses"] = bt_max_loss_trend
        bt_max_loss_range = col_n1.number_input("Max Range Losses", 1, 10, get_bt_val("max_range_losses", 2), 1)
        st.session_state["bt_max_range_losses"] = bt_max_loss_range
        
        bt_trend_cool = col_n2.number_input("Trend Cooldown (bars)", 0, 100, get_bt_val("trend_cooldown", 10), 1)
        st.session_state["bt_trend_cooldown"] = bt_trend_cool
        bt_range_cool = col_n2.number_input("Range Cooldown (bars)", 0, 100, get_bt_val("range_cooldown", 5), 1)
        st.session_state["bt_range_cooldown"] = bt_range_cool

    with st.expander("⏱️ 7. Filtres de Marché & Frais", expanded=False):
        col_m1, col_m2, col_m3 = st.columns(3)
        bt_sessions = col_m1.checkbox("Uniquement Heures Fortes", value=get_bt_val("high_vol_only", False), help="Trade uniquement de 06:00 à 22:00 UTC")
        st.session_state["bt_high_vol_only"] = bt_sessions
        
        bt_fee = col_m2.number_input("Frais par trade (%)", 0.0, 0.5, get_bt_val("fee_pct", 0.1), 0.01)
        st.session_state["bt_fee_pct"] = bt_fee
        
        bt_slippage = col_m3.number_input("Slippage estimé (%)", 0.0, 0.5, get_bt_val("slippage_pct", 0.05), 0.01)
        st.session_state["bt_slippage_pct"] = bt_slippage

    # ─── Import / Export JSON (Bas de page) ─────────────────────
    with st.expander("💾 Sauvegarder / Charger ma Configuration (Fichier JSON)", expanded=False):
        col_ie1, col_ie2 = st.columns(2)
        
        # Export
        import json
        # On capture tout ce qui commence par bt_
        current_params = {k.replace("bt_", ""): v for k, v in st.session_state.items() if k.startswith("bt_") and not k.endswith("_clicked")}
        json_data = json.dumps(current_params, indent=4)
        col_ie1.download_button(
            "📤 Exporter ma config actuelle (.json)",
            data=json_data,
            file_name="suibot_settings.json",
            mime="application/json",
            use_container_width=True
        )
        
        # Import
        uploader_key = f"uploader_{st.session_state.get('uploader_id', 0)}"
        uploaded_file = col_ie2.file_uploader("📥 Importer une config (.json)", type=["json"], key=uploader_key)
        
        if uploaded_file is not None:
            with st.spinner("🧬 Synchronisation des paramètres..."):
                try:
                    import time
                    imported_params = json.load(uploaded_file)
                    for k, v in imported_params.items():
                        st.session_state[f"bt_{k}"] = v
                    
                    # On change l'ID de l'uploader pour le réinitialiser au prochain tour
                    st.session_state["uploader_id"] = st.session_state.get("uploader_id", 0) + 1
                    
                    st.toast("✅ Configuration importée !", icon="🎯")
                    time.sleep(0.5)
                    st.rerun()
                except Exception as e:
                    st.error(f"Erreur de lecture : {e}")

    # ─── Lancer le backtest ─────────────────────────────────────
    if st.button("🚀 Lancer le Backtest", type="primary", use_container_width=True):
        with st.spinner(f"🔬 Backtest en cours sur {days} jours..."):
            try:
                result = backtester.run(
                    days=days,
                    initial_balance=initial_balance,
                    ema_fast=bt_ema_fast,
                    ema_slow=bt_ema_slow,
                    min_atr_pct=bt_min_atr,
                    max_atr_pct=bt_max_atr,
                    risk_per_trade_pct=bt_risk,
                    use_atr_sl=bt_use_atr_sl,
                    sl_atr_multiplier=bt_sl_mult,
                    sl_pct=bt_sl_fixed,
                    use_rr=bt_use_rr,
                    rr_ratio=bt_rr,
                    tp_pct=bt_tp_fixed,
                    trade_high_volume_only=bt_sessions,
                    fee_pct=bt_fee,
                    slippage_pct=bt_slippage,
                    # Nouveaux paramètres régime
                    trend_adx_min=bt_trend_adx_min,
                    trend_ema_slope_min=bt_trend_slope,
                    trend_pullback_buffer=bt_trend_buffer,
                    trend_min_score=bt_trend_score,
                    trend_sl_factor=bt_trend_sl_f,
                    trend_rr_factor=bt_trend_rr_f,
                    max_trend_losses=bt_max_loss_trend,
                    trend_cooldown=bt_trend_cool,
                    range_adx_max=bt_range_adx_max,
                    range_rsi_buy=bt_range_rsi_buy,
                    range_rsi_sell=bt_range_rsi_sell,
                    range_rejection_min=bt_range_rej,
                    range_min_score=bt_range_score,
                    range_sl_factor=bt_range_sl_f,
                    range_rr_factor=bt_range_rr_f,
                    max_range_losses=bt_max_loss_range,
                    range_cooldown=bt_range_cool,
                    no_trade_adx_low=bt_nt_adx_low,
                    no_trade_adx_high=bt_nt_adx_high,
                    chaos_atr_max=bt_chaos_atr,
                    agressivity=bt_agressivity,
                )
                st.session_state["last_backtest"] = result
                db.save_backtest(result.to_dict())
            except Exception as e:
                st.error(f"Erreur backtest : {str(e)}")

    # ─── Résultats ───────────────────────────────────────────────
    result = st.session_state.get("last_backtest")
    if result:
        st.divider()
        st.markdown("### 📊 Résultats du Backtest")

        # KPIs principaux
        col1, col2, col3, col4, col5 = st.columns(5)

        is_profitable = result.total_roi_pct >= 0
        with col1:
            st.metric("ROI Total", f"{result.total_roi_pct:+.2f}%", delta_color="normal")
        with col2:
            st.metric("Winrate", f"{result.winrate:.1f}%")
        with col3:
            st.metric("Profit Factor", f"{result.profit_factor:.2f}")
        with col4:
            st.metric("Max Drawdown", f"-{result.max_drawdown:.1f}%")
        with col5:
            st.metric("Sharpe Ratio", f"{result.sharpe_ratio:.2f}")

        st.markdown("### 🏆 Métriques Avancées (Pro)")
        col_p1, col_p2, col_p3, col_p4, col_p5 = st.columns(5)
        with col_p1:
            st.metric("CAGR", f"{result.cagr:+.2f}%")
        with col_p2:
            st.metric("Calmar Ratio", f"{result.calmar_ratio:.2f}")
        with col_p3:
            st.metric("Expectancy", f"{result.expectancy:+.2f} $")
        with col_p4:
            st.metric("Gross Profit", f"+{result.gross_profit:.2f} $", delta_color="normal")
        with col_p5:
            st.metric("Gross Loss", f"-{result.gross_loss:.2f} $", delta_color="inverse")

        # Métriques secondaires
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Trades", result.total_trades)
        with col2:
            st.metric("Gagnants / Perdants",
                     f"{result.winning_trades} / {result.losing_trades}")
        with col3:
            st.metric("Gain moyen", f"+{result.avg_win:.2f} USDT")
        with col4:
            st.metric("Perte moyenne", f"{result.avg_loss:.2f} USDT")

        # Graphiques
        if result.total_trades > 0:
            fig_bt = create_backtest_chart(result)
            st.plotly_chart(fig_bt, use_container_width=True, key="backtest_chart")

        # Interprétation pédagogique
        st.divider()
        st.markdown("### 💡 Interprétation des Résultats")

        interp_cols = st.columns(2)
        with interp_cols[0]:
            if result.profit_factor > 1.5:
                st.success(f"✅ **Profit Factor {result.profit_factor:.2f}** - Bon système")
            elif result.profit_factor > 1:
                st.warning(f"⚠️ **Profit Factor {result.profit_factor:.2f}** - Profitable mais fragile")
            else:
                st.error(f"❌ **Profit Factor {result.profit_factor:.2f}** - Système perdant")

            if result.sharpe_ratio > 1:
                st.success(f"✅ **Sharpe {result.sharpe_ratio:.2f}** - Bon rapport qualité/risque")
            elif result.sharpe_ratio > 0.5:
                st.warning(f"⚠️ **Sharpe {result.sharpe_ratio:.2f}** - Moyen")
            else:
                st.error(f"❌ **Sharpe {result.sharpe_ratio:.2f}** - Mauvais rapport risque/rendement")

        with interp_cols[1]:
            if result.max_drawdown < 10:
                st.success(f"✅ **Drawdown {result.max_drawdown:.1f}%** - Très bien contrôlé")
            elif result.max_drawdown < 20:
                st.warning(f"⚠️ **Drawdown {result.max_drawdown:.1f}%** - Acceptable")
            else:
                st.error(f"❌ **Drawdown {result.max_drawdown:.1f}%** - Risque élevé")

            if result.total_trades >= 10:
                st.success(f"✅ **{result.total_trades} trades** - Échantillon significatif")
            else:
                st.warning(f"⚠️ **{result.total_trades} trades** - Augmentez la période pour plus de données")

        # Export des résultats
        st.divider()
        st.markdown("### 📥 Exporter les Résultats")
        export_cols = st.columns(3)
        
        with export_cols[0]:
            from app.interface.reports import generate_backtest_markdown_report
            md_report = generate_backtest_markdown_report(result)
            st.download_button(
                "📄 Rapport (Texte/Markdown)",
                data=md_report.encode("utf-8"),
                file_name=f"suibot_backtest_{result.days}j.md",
                mime="text/markdown",
                use_container_width=True,
                help="Ce fichier contient l'analyse complète textuelle.",
            )
            
        with export_cols[1]:
            if result.trades:
                import pandas as pd
                df_trades = pd.DataFrame(result.trades)
                st.download_button(
                    "📊 Trades (CSV)",
                    data=df_trades.to_csv(index=False).encode("utf-8"),
                    file_name=f"suibot_backtest_trades_{result.days}j.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
                
        with export_cols[2]:
            if 'fig_bt' in locals() and fig_bt is not None:
                from app.interface.reports import generate_full_html_report
                full_html = generate_full_html_report(result, fig_bt)
                st.download_button(
                    "🌐 Dossier Complet (HTML)",
                    data=full_html.encode("utf-8"),
                    file_name=f"suibot_dossier_complet_{result.days}j.html",
                    mime="text/html",
                    use_container_width=True,
                    help="Télécharge une page web complète (réplique de cette vue) avec le graphique intégré et les interprétations.",
                )

        # Tableau des trades du backtest
        if result.trades:
            with st.expander("📋 Détail des trades (backtest)"):
                trades_table(result.trades)


def _render_history_tab(db, settings):
    """Onglet historique des trades."""
    mode = settings.trading_mode.value

    st.markdown(f"### 📜 Historique des Trades ({mode})")

    # Stats rapides
    stats = db.get_stats(mode=mode)
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Trades", stats.get("total_trades", 0))
    with col2:
        winrate = stats.get("winrate", 0)
        st.metric("Winrate", f"{winrate:.1f}%")
    with col3:
        total_pnl = stats.get("total_pnl", 0) or 0
        st.metric("PnL Total", f"{total_pnl:+.2f} USDT")
    with col4:
        total_fees = stats.get("total_fees", 0) or 0
        st.metric("Frais payés", f"{total_fees:.4f} USDT")

    st.divider()

    # Filtres
    col_filter1, col_filter2 = st.columns(2)
    with col_filter1:
        status_filter = st.selectbox(
            "Filtrer par statut",
            ["Tous", "CLOSED", "OPEN"],
            key="history_status_filter",
        )
    with col_filter2:
        limit = st.number_input("Nombre à afficher", 10, 500, 50, key="history_limit")

    status_arg = None if status_filter == "Tous" else status_filter
    trades = db.get_trades(mode=mode, status=status_arg, limit=limit)

    # Tableau
    trades_table(trades)

    # Export CSV
    if trades:
        import pandas as pd
        df_export = pd.DataFrame(trades)
        csv = df_export.to_csv(index=False).encode("utf-8")
        st.download_button(
            "📥 Exporter en CSV",
            data=csv,
            file_name=f"suibot_trades_{mode.lower()}.csv",
            mime="text/csv",
        )


def _render_education_tab():
    """Onglet éducation avec glossaire et conseils."""
    st.markdown("### 📚 Centre Éducatif")

    edu_tab1, edu_tab2, edu_tab3 = st.tabs(["📖 Glossaire", "🧠 Conseils", "❓ FAQ"])

    with edu_tab1:
        # Sélection par catégorie
        categories = get_categories()
        selected_category = st.selectbox(
            "Filtrer par catégorie",
            ["Tous"] + categories,
            key="glossary_category",
        )

        for term, data in GLOSSARY.items():
            if selected_category != "Tous" and data.get("category") != selected_category:
                continue

            with st.expander(f"{data['emoji']} {term} — *{data['short']}*"):
                st.markdown(data["long"])
                st.markdown(
                    f"<span style='color:#94A3B8; font-size:0.75rem;'>Catégorie : {data.get('category', 'Général')}</span>",
                    unsafe_allow_html=True,
                )

    with edu_tab2:
        st.markdown("### 🧠 Conseils de Psychologie Trading")
        for tip in PSYCHOLOGIE_TIPS:
            with st.expander(tip["title"]):
                st.markdown(tip["tip"])

        st.divider()
        st.markdown("### 📊 Règles d'Or du Trading")
        rules = [
            "**Règle n°1** : Ne jamais risquer plus de 1-2% par trade",
            "**Règle n°2** : Toujours avoir un Stop Loss avant d'entrer",
            "**Règle n°3** : Le ratio Risque/Récompense doit être ≥ 1.5",
            "**Règle n°4** : Ne pas trader sous l'émotion",
            "**Règle n°5** : Paper trader minimum 30 jours avant le mode réel",
            "**Règle n°6** : N'investir que ce que vous acceptez de perdre totalement",
            "**Règle n°7** : Diversifier — ne pas mettre tout sur une seule crypto",
            "**Règle n°8** : Tenir un journal de trading et analyser vos erreurs",
        ]
        for rule in rules:
            st.markdown(f"- {rule}")

    with edu_tab3:
        faqs = [
            ("Pourquoi utiliser l'EMA 50 ?",
             "L'EMA 50 est un consensus parmi les traders institutionnels. "
             "Sur un timeframe 15m, elle représente ~12h de prix. "
             "Les grands acteurs du marché l'utilisent pour identifier les tendances, "
             "ce qui crée des rebonds naturels dessus."),
            ("Pourquoi limiter le risque à 1% ?",
             "Avec 1% de risque par trade, il faudrait 100 pertes consécutives "
             "pour perdre tout votre capital. Même avec un winrate de 40%, "
             "un ratio R/R de 2:1 vous rend profitable à long terme."),
            ("Le paper trading est-il vraiment réaliste ?",
             "Ce bot simule : les vrais prix du marché, les frais (0.1%), "
             "et un slippage réaliste (0.05%). "
             "Les résultats sont très proches de la réalité, "
             "sauf pour les très gros ordres qui peuvent bouger le marché."),
            ("Quand passer en mode réel ?",
             "Seulement si : vous êtes profitable en paper trading sur 30+ jours, "
             "vous comprenez chaque aspect du bot, "
             "vous commencez avec le minimum (idéalement 50-100€), "
             "et vous pouvez perdre ce montant sans problème."),
            ("Que faire si le bot perd ?",
             "Arrêtez le bot et analysez : Pourquoi les trades ont-ils échoué ? "
             "Les conditions de marché ont-elles changé ? "
             "Les paramètres sont-ils adaptés ? "
             "Ne modifiez jamais les paramètres en panique."),
        ]
        for question, answer in faqs:
            with st.expander(f"❓ {question}"):
                st.markdown(answer)


def _render_logs_tab():
    """Onglet des logs en temps réel."""
    st.markdown("### 🖥️ Logs Temps Réel")

    col1, col2 = st.columns([3, 1])
    with col1:
        filter_level = st.selectbox(
            "Niveau de log",
            ["ALL", "DEBUG", "INFO", "WARNING", "ERROR"],
            key="log_filter",
        )
    with col2:
        if st.button("🗑️ Effacer", key="clear_logs"):
            from app.core.logger import clear_log_buffer
            clear_log_buffer()
            st.success("Logs effacés")

    logs = get_log_buffer()

    if filter_level != "ALL":
        logs = [l for l in logs if l.get("level") == filter_level]

    if not logs:
        st.info("Aucun log disponible. Démarrez le bot pour voir les logs.")
        return

    # Affichage des logs dans un conteneur scrollable
    log_html = "\n".join(log_entry_html(log) for log in reversed(logs[-100:]))

    st.markdown(
        f"""
        <div style="
            background:rgba(10,14,26,0.9);
            border:1px solid rgba(148,163,184,0.2);
            border-radius:8px;
            padding:12px;
            height:500px;
            overflow-y:auto;
            font-family:'Fira Code', 'Courier New', monospace;
        ">
            {log_html}
        </div>
        """,
        unsafe_allow_html=True,
    )
