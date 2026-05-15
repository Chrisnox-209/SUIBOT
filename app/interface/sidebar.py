"""
Sidebar Streamlit - Panneau de configuration et contrôles du bot.
"""

from __future__ import annotations

import streamlit as st

from app.core.constants import (
    AVAILABLE_TIMEFRAMES,
    MAX_LEVERAGE,
    MIN_LEVERAGE,
)
from app.educational.glossary import get_tooltip
from app.educational.warnings import (
    REAL_MODE_CONFIRMATION_TEXT,
    get_leverage_warning,
)


def render_sidebar(bot=None) -> dict:
    """
    Affiche la sidebar complète avec tous les réglages.

    Returns:
        Dict avec tous les paramètres configurés par l'utilisateur
    """
    settings_dict = {}

    with st.sidebar:
        # ─── Logo & titre ────────────────────────────────────────
        st.markdown(
            """
            <div style="text-align:center; padding:16px 0 8px 0;">
                <p style="font-size:2rem; margin:0;">🤖</p>
                <h2 style="
                    background: linear-gradient(135deg, #00D4FF, #7B61FF);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                    font-size:1.4rem; margin:4px 0;
                ">SUIBot</h2>
                <p style="color:#94A3B8; font-size:0.75rem; margin:0;">v1.0 · SUI/USDT Trading</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()

        # ─── Mode Trading ────────────────────────────────────────
        st.markdown("#### ⚙️ Mode de Trading")

        mode = st.radio(
            "Mode",
            options=["PAPER 📄 (Simulation)", "REAL 🔴 (Réel)"],
            index=0,
            help="PAPER = simulation sécurisée avec de l'argent fictif.\nREAL = vrai argent, vrais risques !",
            label_visibility="collapsed",
        )
        is_real = "REAL" in mode
        settings_dict["is_real_mode"] = is_real

        if is_real:
            st.warning("⚠️ Mode RÉEL activé - Argent réel !")
            understand = st.checkbox(
                "✅ Je comprends les risques et j'ai lu le guide",
                key="understand_risks",
            )
            settings_dict["real_mode_confirmed"] = understand
            if not understand:
                st.error("Vous devez cocher la case pour activer le mode réel")
        else:
            st.success("✅ Mode PAPER - Aucun risque financier")

        st.divider()

        # ─── Paramètres marché ───────────────────────────────────
        st.markdown("#### 📊 Marché")

        timeframe = st.selectbox(
            "Timeframe",
            options=AVAILABLE_TIMEFRAMES,
            index=AVAILABLE_TIMEFRAMES.index("15m"),
            help="Durée de chaque bougie. 15m = chaque bougie dure 15 minutes.\nLe bot analyse et décide à la clôture de chaque bougie.",
        )
        settings_dict["timeframe"] = timeframe

        st.divider()

        # ─── Paramètres stratégie ────────────────────────────────
        st.markdown("#### 📈 Stratégie EMA Pullback")

        ema_period = st.slider(
            "Période EMA",
            min_value=10,
            max_value=200,
            value=50,
            step=5,
            help="Nombre de bougies pour calculer l'EMA.\nEMA 50 = moyenne des 50 dernières clôtures.\n🔍 Cliquez sur 'Glossaire' pour en savoir plus.",
        )
        settings_dict["ema_period"] = ema_period

        col1, col2 = st.columns(2)
        with col1:
            tp_pct = st.number_input(
                "Take Profit %",
                min_value=0.5,
                max_value=20.0,
                value=3.0,
                step=0.5,
                format="%.1f",
                help="Objectif de gain en %. Ex: 3.0 = le bot vend quand le prix monte de +3%.\n🎯 Plus le TP est élevé, plus les trades sont rares.",
            )
            settings_dict["take_profit_pct"] = tp_pct

        with col2:
            sl_pct = st.number_input(
                "Stop Loss %",
                min_value=0.1,
                max_value=10.0,
                value=1.5,
                step=0.5,
                format="%.1f",
                help="Perte maximale acceptée en %. Ex: 1.5 = le bot vend si le prix chute de -1.5%.\n🛑 TOUJOURS configurer un Stop Loss !",
            )
            settings_dict["stop_loss_pct"] = sl_pct

        # Validation TP > SL
        if tp_pct <= sl_pct:
            st.error(f"❌ TP ({tp_pct}%) doit être > SL ({sl_pct}%)")
        else:
            rr = tp_pct / sl_pct
            color = "green" if rr >= 2 else "orange" if rr >= 1.5 else "red"
            st.markdown(f"Ratio R/R : :{color}[**{rr:.1f}:1**]")

        st.divider()

        # ─── Gestion du risque ───────────────────────────────────
        st.markdown("#### 🛡️ Gestion du Risque")

        risk_pct = st.slider(
            "Risque par trade (%)",
            min_value=0.1,
            max_value=3.0,
            value=1.0,
            step=0.1,
            format="%.1f%%",
            help="Pourcentage maximum du portefeuille risqué par trade.\n✅ 1% recommandé pour les débutants.\n⚠️ Ne jamais dépasser 2% sur un petit capital.",
        )
        settings_dict["risk_pct"] = risk_pct

        leverage = st.select_slider(
            "Levier",
            options=[1, 2, 3],
            value=1,
            help="Multiplicateur de position.\nx1 = pas de levier (recommandé débutants)\nx2 = risque doublé\nx3 = risque triplé",
        )
        settings_dict["leverage"] = leverage
        st.markdown(f"ℹ️ *{get_leverage_warning(leverage)}*")

        max_daily_trades = st.number_input(
            "Max trades/jour",
            min_value=1,
            max_value=20,
            value=5,
            help="Limite le nombre de trades par jour pour éviter le overtrading.",
        )
        settings_dict["max_daily_trades"] = max_daily_trades

        cooldown = st.number_input(
            "Cooldown entre trades (min)",
            min_value=0,
            max_value=240,
            value=30,
            help="Délai minimum en minutes entre deux trades.\nÉvite d'ouvrir plusieurs trades trop rapidement.",
        )
        settings_dict["cooldown_minutes"] = cooldown

        st.divider()

        # ─── Options avancées ────────────────────────────────────
        with st.expander("⚙️ Options avancées"):
            trailing_stop = st.checkbox(
                "Trailing Stop",
                value=False,
                help="Le Stop Loss se déplace automatiquement avec le prix.\nProtège les gains lors d'une forte montée.",
            )
            settings_dict["trailing_stop"] = trailing_stop

            if trailing_stop:
                trailing_pct = st.number_input(
                    "Distance Trailing Stop (%)",
                    min_value=0.1,
                    max_value=5.0,
                    value=1.0,
                    step=0.1,
                    format="%.1f",
                )
                settings_dict["trailing_stop_pct"] = trailing_pct

            vol_multiplier = st.number_input(
                "Filtre Volume (x moyenne)",
                min_value=1.0,
                max_value=5.0,
                value=1.5,
                step=0.1,
                format="%.1f",
                help="Le volume doit être X fois supérieur à la moyenne pour valider le signal.",
            )
            settings_dict["min_volume_multiplier"] = vol_multiplier

            max_spread = st.number_input(
                "Spread max (%)",
                min_value=0.01,
                max_value=1.0,
                value=0.3,
                step=0.05,
                format="%.2f",
                help="Écart maximum bid/ask autorisé en %.\nUn spread élevé = coûts de transaction plus élevés.",
            )
            settings_dict["max_spread_pct"] = max_spread

            max_drawdown = st.slider(
                "Drawdown max avant arrêt (%)",
                min_value=1.0,
                max_value=30.0,
                value=10.0,
                step=1.0,
                format="%.0f%%",
                help="Si le portefeuille perd plus que ce % depuis son pic,\nle bot s'arrête automatiquement.",
            )
            settings_dict["max_drawdown_pct"] = max_drawdown

        st.divider()

        # ─── Boutons de contrôle ─────────────────────────────────
        st.markdown("#### 🎮 Contrôles")

        col_start, col_stop = st.columns(2)

        with col_start:
            start_btn = st.button(
                "▶️ START",
                use_container_width=True,
                type="primary",
                key="btn_start",
            )
            settings_dict["start_clicked"] = start_btn

        with col_stop:
            stop_btn = st.button(
                "⏹ STOP",
                use_container_width=True,
                key="btn_stop",
            )
            settings_dict["stop_clicked"] = stop_btn

        # ─── Bouton PANIC ────────────────────────────────────────
        panic_btn = st.button(
            "🚨 PANIC SELL",
            use_container_width=True,
            type="secondary",
            key="btn_panic",
            help="Vend immédiatement toute position ouverte au prix du marché.",
        )
        settings_dict["panic_clicked"] = panic_btn

        if panic_btn:
            st.error("⚠️ PANIC SELL déclenché ! Fermeture immédiate de la position.")

        st.divider()

        # ─── Capital paper ───────────────────────────────────────
        if not is_real:
            st.markdown("#### 💰 Paper Trading")

            paper_balance = st.number_input(
                "Capital initial (USDT)",
                min_value=10.0,
                max_value=10000.0,
                value=100.0,
                step=10.0,
                help="Capital fictif pour la simulation.",
            )
            settings_dict["paper_balance"] = paper_balance

            reset_paper = st.button(
                "🔄 Reset Paper Wallet",
                use_container_width=True,
                key="btn_reset_paper",
                help="Remet le portefeuille fictif à zéro.",
            )
            settings_dict["reset_paper_clicked"] = reset_paper

        st.divider()

        # ─── Info ────────────────────────────────────────────────
        st.markdown(
            """
            <div style="
                background:rgba(0,212,255,0.05);
                border:1px solid rgba(0,212,255,0.2);
                border-radius:8px;
                padding:10px;
                text-align:center;
            ">
                <p style="color:#94A3B8; font-size:0.7rem; margin:0;">
                    🤖 SUIBot v1.0 · Mode éducatif<br>
                    ⚠️ Ce n'est pas du conseil financier
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    return settings_dict
