"""
SUIBot - Point d'entrée principal de l'application Streamlit.

Architecture :
- Streamlit gère l'interface utilisateur et le cycle de rafraîchissement
- Le bot tourne dans un thread séparé (non-bloquant)
- La session Streamlit maintient l'état du bot entre les refreshs

Lancement :
    uv run streamlit run app/main.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ajouter le répertoire racine au PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st

# ─── Configuration de la page (DOIT être en premier) ─────────────
st.set_page_config(
    page_title="SUIBot - Trading Dashboard",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://github.com/suibot/suibot",
        "Report a bug": "https://github.com/suibot/suibot/issues",
        "About": "SUIBot v1.0 - Bot de trading algorithmique SUI/USDT",
    },
)

# ─── Injections CSS ───────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Fira+Code:wght@400;500&display=swap');

    /* Base */
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    /* Background principal */
    .main .block-container {
        background: #0A0E1A;
        padding-top: 1rem;
    }

    .stApp {
        background: linear-gradient(135deg, #0A0E1A 0%, #0D1425 50%, #0A0E1A 100%);
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: #111827 !important;
        border-right: 1px solid rgba(148,163,184,0.1);
    }

    [data-testid="stSidebar"] .stMarkdown p {
        color: #94A3B8;
    }

    /* Metric Cards */
    .metric-card {
        background: linear-gradient(135deg, rgba(17,24,39,0.95) 0%, rgba(30,41,59,0.8) 100%);
        border: 1px solid rgba(148,163,184,0.15);
        border-radius: 12px;
        padding: 16px;
        margin: 4px 0;
        transition: transform 0.2s ease, border-color 0.2s ease;
        backdrop-filter: blur(10px);
    }

    .metric-card:hover {
        transform: translateY(-2px);
        border-color: rgba(0,212,255,0.3);
    }

    .metric-label {
        color: #94A3B8;
        font-size: 0.8rem;
        font-weight: 500;
        margin: 0 0 6px 0;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    .metric-value {
        color: #E2E8F0;
        font-size: 1.4rem;
        font-weight: 700;
        margin: 0;
        letter-spacing: -0.02em;
    }

    /* Tabs */
    [data-testid="stHorizontalBlock"] .stTabs {
        background: transparent;
    }

    .stTabs [data-baseweb="tab-list"] {
        background: rgba(17,24,39,0.9);
        border-radius: 10px;
        padding: 4px;
        border: 1px solid rgba(148,163,184,0.1);
        gap: 4px;
    }

    .stTabs [data-baseweb="tab"] {
        background: transparent;
        color: #94A3B8;
        border-radius: 8px;
        padding: 8px 16px;
        font-weight: 500;
        transition: all 0.2s ease;
    }

    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #00D4FF22, #7B61FF22) !important;
        color: #00D4FF !important;
        border: 1px solid rgba(0,212,255,0.3) !important;
    }

    /* Boutons */
    .stButton > button {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.2s ease;
    }

    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #00D4FF, #7B61FF) !important;
        border: none !important;
        color: white !important;
    }

    .stButton > button[kind="primary"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(0,212,255,0.3) !important;
    }

    /* Métriques Streamlit */
    [data-testid="metric-container"] {
        background: rgba(17,24,39,0.8);
        border: 1px solid rgba(148,163,184,0.15);
        border-radius: 10px;
        padding: 12px;
    }

    [data-testid="metric-container"] label {
        color: #94A3B8 !important;
    }

    /* Inputs */
    .stSelectbox > div > div,
    .stNumberInput > div > div,
    .stTextInput > div > div {
        background: rgba(17,24,39,0.9) !important;
        border-color: rgba(148,163,184,0.2) !important;
        color: #E2E8F0 !important;
        border-radius: 8px !important;
    }

    /* Slider */
    .stSlider > div {
        padding-top: 8px;
    }

    /* Expander */
    .streamlit-expanderHeader {
        background: rgba(17,24,39,0.6) !important;
        border-radius: 8px !important;
        color: #E2E8F0 !important;
    }

    /* Divider */
    hr {
        border-color: rgba(148,163,184,0.15) !important;
    }

    /* Scrollbar */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: #0A0E1A; }
    ::-webkit-scrollbar-thumb { background: #374151; border-radius: 3px; }
    ::-webkit-scrollbar-thumb:hover { background: #4B5563; }

    /* Alertes */
    .stAlert {
        border-radius: 8px;
    }

    /* DataFrames */
    .stDataFrame {
        border-radius: 8px;
        overflow: hidden;
    }

    /* Spinner */
    .stSpinner > div {
        border-color: #00D4FF !important;
    }

    /* Toast notifications */
    .stToast {
        background: #111827 !important;
        border: 1px solid rgba(0,212,255,0.3) !important;
    }

    /* Header gradient */
    .app-header {
        background: linear-gradient(135deg, #0A0E1A, #1a1f35);
        padding: 20px 0 10px 0;
        margin-bottom: 20px;
        border-bottom: 1px solid rgba(0,212,255,0.2);
    }

    /* Animations */
    @keyframes pulse-glow {
        0%, 100% { box-shadow: 0 0 5px rgba(0,200,150,0.3); }
        50% { box-shadow: 0 0 20px rgba(0,200,150,0.6); }
    }

    .pulse-success { animation: pulse-glow 2s infinite; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ─── Imports après configuration ─────────────────────────────────
from app.core.config import Settings, TradingMode, reload_settings
from app.core.logger import setup_logger
from app.data.database import Database
from app.data.market_data import MarketData
from app.interface.dashboard import render_dashboard
from app.interface.sidebar import render_sidebar
from app.trading.bot import TradingBot
from app.trading.strategy import Backtester


# ─── Initialisation de la session ────────────────────────────────

def init_session():
    """Initialise les variables de session Streamlit."""
    if "bot" not in st.session_state:
        st.session_state.bot = None
    if "settings" not in st.session_state:
        st.session_state.settings = None
    if "db" not in st.session_state:
        st.session_state.db = None
    if "market_data" not in st.session_state:
        st.session_state.market_data = None
    if "backtester" not in st.session_state:
        st.session_state.backtester = None
    if "last_backtest" not in st.session_state:
        st.session_state.last_backtest = None
    if "initialized" not in st.session_state:
        st.session_state.initialized = False


def initialize_components(ui_settings: dict) -> tuple:
    """
    Crée ou recrée les composants selon les settings de l'UI.

    Returns:
        Tuple (settings, db, market_data, bot, backtester)
    """
    # Charger les settings de base depuis .env
    try:
        base_settings = Settings()
    except Exception:
        base_settings = Settings(trading_mode="PAPER")

    # Surcharger avec les paramètres de l'UI
    mode = TradingMode.REAL if ui_settings.get("is_real_mode") else TradingMode.PAPER

    # Valider mode réel
    if mode == TradingMode.REAL and not ui_settings.get("real_mode_confirmed"):
        mode = TradingMode.PAPER

    try:
        settings = reload_settings(
            trading_mode=mode.value,
            ema_period=ui_settings.get("ema_period", 50),
            take_profit_pct=ui_settings.get("take_profit_pct", 3.0),
            stop_loss_pct=ui_settings.get("stop_loss_pct", 1.5),
            leverage=ui_settings.get("leverage", 1),
            max_risk_per_trade_pct=ui_settings.get("risk_pct", 1.0),
            max_daily_trades=ui_settings.get("max_daily_trades", 5),
            cooldown_minutes=ui_settings.get("cooldown_minutes", 30),
            min_volume_multiplier=ui_settings.get("min_volume_multiplier", 1.5),
            trailing_stop=ui_settings.get("trailing_stop", False),
            trailing_stop_pct=ui_settings.get("trailing_stop_pct", 1.0),
            paper_initial_balance=ui_settings.get("paper_balance", 100.0),
            timeframe=ui_settings.get("timeframe", "15m"),
        )
    except Exception as e:
        st.warning(f"⚠️ Paramètre invalide : {str(e)}")
        settings = base_settings

    # Setup logger
    setup_logger(log_level="INFO", log_file=settings.log_file_resolved)

    # Composants
    db = Database(settings.db_path_resolved)
    market_data = MarketData(settings)
    bot = TradingBot(settings, db)
    backtester = Backtester(settings, market_data)

    return settings, db, market_data, bot, backtester


# ══════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════

def main():
    """Point d'entrée principal de l'application."""

    init_session()

    # ─── Header ──────────────────────────────────────────────────
    st.markdown(
        """
        <div class="app-header">
            <div style="display:flex; align-items:center; gap:16px; padding:0 1rem;">
                <span style="font-size:2rem;">🤖</span>
                <div>
                    <h1 style="
                        background: linear-gradient(135deg, #00D4FF, #7B61FF);
                        -webkit-background-clip: text;
                        -webkit-text-fill-color: transparent;
                        font-size:1.8rem; margin:0; font-weight:800;
                    ">SUIBot</h1>
                    <p style="color:#94A3B8; margin:0; font-size:0.85rem;">
                        Bot de trading algorithmique SUI/USDT · EMA 50 Pullback
                    </p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ─── Sidebar - Récupérer les paramètres ──────────────────────
    ui_settings = render_sidebar()

    # ─── Initialisation des composants ───────────────────────────
    if not st.session_state.initialized:
        with st.spinner("🔄 Initialisation du bot..."):
            try:
                settings, db, market_data, bot, backtester = initialize_components(ui_settings)
                st.session_state.settings = settings
                st.session_state.db = db
                st.session_state.market_data = market_data
                st.session_state.bot = bot
                st.session_state.backtester = backtester
                st.session_state.initialized = True
            except Exception as e:
                st.error(f"❌ Erreur d'initialisation : {str(e)}")
                st.stop()

    # Récupérer les composants depuis la session
    bot: TradingBot = st.session_state.bot
    settings: Settings = st.session_state.settings
    db: Database = st.session_state.db
    market_data: MarketData = st.session_state.market_data
    backtester: Backtester = st.session_state.backtester

    # ─── Gestion des actions de la sidebar ───────────────────────
    if ui_settings.get("start_clicked") and not bot.is_running:
        try:
            # Recréer le bot avec les nouveaux settings
            settings, db, market_data, bot, backtester = initialize_components(ui_settings)
            st.session_state.settings = settings
            st.session_state.db = db
            st.session_state.market_data = market_data
            st.session_state.bot = bot
            st.session_state.backtester = backtester

            bot.start()
            st.toast("🚀 Bot démarré !", icon="✅")
        except Exception as e:
            st.error(f"❌ Impossible de démarrer : {str(e)}")

    if ui_settings.get("stop_clicked") and bot.is_running:
        bot.stop()
        st.toast("⏹ Bot arrêté", icon="ℹ️")

    if ui_settings.get("panic_clicked"):
        result = bot.panic_sell()
        if result:
            pnl = result.get("net_pnl", 0)
            if pnl >= 0:
                st.success(f"✅ Panic Sell exécuté | PnL: +{pnl:.2f} USDT")
            else:
                st.warning(f"⚠️ Panic Sell exécuté | Perte: {pnl:.2f} USDT")
        else:
            st.info("ℹ️ Aucune position à liquider")

    if ui_settings.get("reset_paper_clicked"):
        bot.stop()
        if bot.paper_wallet:
            bot.paper_wallet.reset()
        st.toast("🔄 Portefeuille paper réinitialisé", icon="✅")
        st.session_state.initialized = False
        st.rerun()

    # ─── Dashboard principal ──────────────────────────────────────
    render_dashboard(
        bot=bot,
        market_data=market_data,
        db=db,
        settings=settings,
        backtester=backtester,
    )

    # ─── Auto-refresh ─────────────────────────────────────────────
    if bot.is_running:
        import time
        refresh_interval = settings.refresh_interval_seconds

        # Afficher le countdown
        st.markdown(
            f"""
            <div style="
                position:fixed; bottom:20px; right:20px;
                background:rgba(17,24,39,0.9);
                border:1px solid rgba(0,212,255,0.3);
                border-radius:20px;
                padding:6px 14px;
                font-size:0.75rem; color:#94A3B8;
                backdrop-filter:blur(10px);
                z-index:999;
            ">
                🔄 Actualisation dans {refresh_interval}s
            </div>
            """,
            unsafe_allow_html=True,
        )

        time.sleep(refresh_interval)
        st.rerun()


if __name__ == "__main__":
    main()
