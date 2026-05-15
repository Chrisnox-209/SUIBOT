# 🤖 SUIBot v2 — Mini Lab Quantitatif Éducatif SUI/USDT

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32+-red.svg)](https://streamlit.io/)
[![CCXT](https://img.shields.io/badge/CCXT-4.3+-green.svg)](https://github.com/ccxt/ccxt)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> ⚠️ **Disclaimer légal** : Ce projet est fourni à des **fins éducatives uniquement**. Le trading de cryptomonnaies comporte un risque de perte totale du capital. Ce bot n'est pas un conseil financier. Utilisez-le à vos propres risques.

SUIBot v2 est une plateforme autonome (SaaS local) de trading algorithmique, conçue en Python avec une interface Streamlit professionnelle. La version 2 transforme le bot en un **mini-lab quantitatif** capable de filtrer intelligemment le marché, d'expliquer toutes ses décisions et de survivre à différentes conditions de marché.

---

## 📸 Aperçu de l'Interface

```text
┌─────────────────────────────────────────────────────────┐
│  🤖 SUIBot v2 — Dashboard          [PAPER] [RUNNING]     │
├──────────────┬──────────────────────────────────────────┤
│  SIDEBAR     │  📊 Live  🔬 Backtest  📓 Journal  🌍 Régime│
│  ─────────── │  ────────────────────────────────────────│
│  Mode: PAPER │  💰 Portfolio: $103.42  📈 ROI: +3.42%   │
│  TF: 15m     │  🌍 Régime: TREND_UP (conf: 81%)         │
│  Score: 82%  │  📊 Score Signal: 82/100 [STRONG]        │
│  ─────────── │  ────────────────────────────────────────│
│  [▶️ START]  │  [CANDLESTICK + EMA50 + VOLUME]          │
│  [⏹ STOP]   │  📓 [Journal des décisions PASS/FAIL]    │
│  [🚨 PANIC] │  📈 [Walk-Forward Results]               │
└──────────────┴──────────────────────────────────────────┘
```

---

## ⚙️ Comment fonctionne le Bot ? (Architecture complète)

### 1. L'Orchestrateur (`TradingBot`) — Architecture Event-Driven Multithreadée

Le bot tourne dans un **thread séparé** et ne prend ses décisions **qu'à la clôture complète d'une bougie de 15 minutes** (jamais en cours de formation). La boucle principale exécute le cycle suivant toutes les ~30 secondes :

1. Récupère le prix actuel
2. Met à jour le trailing stop si une position est ouverte
3. Vérifie SL/TP → ferme si nécessaire
4. Si pas de position → récupère 200 bougies OHLCV
5. Calcule les indicateurs techniques (EMA, ATR, RSI, Volume...)
6. Évalue le **filtre de régime** de marché (macro)
7. Calcule le **score pondéré** du signal (micro)
8. Si score suffisant → vérifie les règles de risque → ouvre position

---

### 2. Filtre de Régime de Marché (`market_regime.py`) — NOUVEAU

Avant toute évaluation de signal, le bot interroge le filtre de régime. **Il ne trade que si le marché est en tendance haussière confirmée**.

**3 régimes :**

| Régime | Description | Action |
|---|---|---|
| `TREND_UP` | ADX > 25 + pente EMA positive | ✅ Autorise les LONG (+30 pts) |
| `TREND_DOWN` | ADX > 25 + pente EMA négative | 🚫 Bloque le trading |
| `RANGE` | ADX < 25 ou EMA plate | 🚫 Bloque le trading |

**Méthodes d'analyse (toutes basées sur la bougie clôturée) :**

- **ADX** via `pandas_ta` — Force de la tendance (0-100). Seuil : 25 = tendance, 40 = forte tendance.
- **Pente EMA50** — Calcul du slope sur 5 bougies. > +0.02%/bougie = bullish, < -0.02% = bearish.
- **ATR%** — Pénalise le score de confiance si volatilité > 3% (marché chaotique).

**Sortie :**
```python
RegimeResult(
    regime=Regime.TREND_UP,
    confidence=0.81,   # 0.0 - 1.0
    adx=32.5,
    ema_slope_pct=0.04,
    allows_long=True,
    reason="ADX fort (32.5) | EMA monte (+0.040% / bougie)"
)
```

---

### 3. Système de Scoring Pondéré (`signals.py`) — AMÉLIORÉ v2

Le système TRUE/FALSE a été remplacé par un **scoring pondéré sur 100 points** pour quantifier la force de chaque signal.

| Condition | Poids | Ce qui est vérifié |
|---|---|---|
| 🌍 Régime favorable | **+30 pts** | Résultat du MarketRegimeFilter ci-dessus |
| 📈 EMA Trend | **+25 pts** | Close > EMA50 |
| 🔄 Pullback vers EMA | **+20 pts** | Low ≤ EMA50 + 0.5% de tolérance |
| 📊 Volume élevé | **+15 pts** | Volume ratio ≥ 1.5× la moyenne |
| 🕯️ Bougie haussière | **+10 pts** | Corps vert > 0.1% |
| ⚡ Pénalité volatilité | **-10 pts** | ATR > 3% (marché trop volatil) |

**Seuils de décision :**
- Score ≥ 80 → **STRONG SIGNAL** → Position ouverte
- Score 60–79 → **WEAK SIGNAL** → Position ouverte (conditionnel)
- Score < 60 → **NO TRADE** → Signal rejeté

**Sortie du signal :**
```python
Signal(
    type="LONG",
    entry_price=1.523,
    stop_loss_price=1.500,
    take_profit_price=1.568,
    confidence=82.0,   # score / 100 * 100
    reasons=["Score fort 82/100 - LONG ouvert", "..."]
)
```

---

### 4. Journal de Décisions (`decision_logger.py`) — NOUVEAU

**Chaque bougie analysée est loggée** dans `logs/decisions.jsonl` (JSONL = une décision par ligne). Le journal est accessible depuis l'onglet "📓 Journal" du Dashboard.

**Format d'une entrée (format lisible console) :**
```
[2026-05-09 15:00] SUI/USDT 15m
  Regime       : TREND_UP (conf: 81%)
  EMA Trend    : PASS  Close 1.523 > EMA 1.498
  Pullback     : PASS  Low proche EMA (écart 0.3%)
  Volume       : FAIL  Ratio 1.2x < 1.5x requis
  ATR Filter   : PASS  ATR 1.8% < 3%
  Score        : 70/100 (70%)
  => REJECTED | Score insuffisant | FAIL: Volume
```

**Stockage :** Fichier JSONL persistant + buffer mémoire de 200 décisions pour affichage temps réel dans l'UI. Chaque entrée contient le régime, les conditions, le score, la décision et les paramètres du marché.

---

### 5. Trailing Stop Intelligent (`trailing_stop.py`) — NOUVEAU

Deux modes de protection des gains **une fois la position ouverte** :

#### Mode 1 : Break-Even Automatique
Dès que le trade atteint `+1R` de profit (où `1R = distance SL initial`), le Stop Loss est remonté **exactement au prix d'entrée**. Vous ne pouvez plus perdre sur ce trade.

*Exemple : Entrée @ 1.50, SL @ 1.475 (distance 1R = 0.025). Dès que le prix atteint 1.525 → SL déplacé à 1.50.*

#### Mode 2 : ATR Trailing
Le SL suit le prix à la hausse en maintenant un buffer de `ATR × 1.5`. Si le prix monte à 1.60 et ATR = 0.02, le nouveau SL = 1.60 - (0.02 × 1.5) = 1.57.

**Règle absolue** : Le SL ne peut que **monter**, jamais descendre. La protection augmente avec les gains.

---

### 6. Gardien du Capital (`risk_management.py`) — Survival First

Le RiskManager est le **dernier verrou** avant l'ouverture de position. Il a le pouvoir de veto absolu et vérifie dans l'ordre :

| Vérification | Condition de blocage |
|---|---|
| Balance minimale | Balance < 5 USDT |
| Limite journalière | ≥ `MAX_DAILY_TRADES` trades aujourd'hui |
| Cooldown | Moins de `COOLDOWN_MINUTES` depuis le dernier trade |
| Pertes consécutives | ≥ `MAX_CONSECUTIVE_LOSSES` pertes → **suspension 4h** |
| Drawdown max | Perte totale ≥ `MAX_DRAWDOWN_PCT`% → **arrêt total** |

**Formule de taille de position (Kelly-like) :**
```
Taille (unités) = (Balance × Risk%) / (SL% × Prix_entrée)
```
*Garantit de perdre EXACTEMENT `Risk%` du capital si le SL est touché.*

*Exemple : Balance=100 USDT, Risk=1%, SL=1.5%, Prix=1.50 USDT → Taille = 44.4 SUI (perte max = 1 USDT)*

---

### 7. Walk-Forward Backtesting (`walk_forward.py`) — NOUVEAU

Évite l'overfitting en validant la stratégie sur des **périodes hors-échantillon** (non utilisées pour l'optimisation).

**Méthode rolling window :**
```
Fenêtre 1 : [Train: Jan]  → [Test: Fév]
Fenêtre 2 : [Train: Fév]  → [Test: Mar]
Fenêtre 3 : [Train: Mar]  → [Test: Avr]
...
```

**Métriques calculées par fenêtre :**
- Winrate, Profit Factor, Max Drawdown, Sharpe Ratio, ROI%
- **Consistency Score** (clé) : % de fenêtres avec ROI > 0. Un score > 60% indique une stratégie robuste.

**Résumé global :**
```python
WalkForwardResult(
    avg_winrate=58.3,
    avg_profit_factor=1.42,
    avg_max_drawdown=6.1,
    avg_sharpe=0.91,
    consistency_score=0.75,  # 75% des fenêtres profitables
)
```

---

### 8. Simulation Paper Trading (`paper_wallet.py`)

La simulation n'est pas naïve — elle inclut toutes les frictions réelles :
- **Prix réels** : CCXT connecté à Binance (pas simulé)
- **Frais** : 0.1% taker fee (Binance) sur chaque ouverture ET fermeture
- **Slippage** : 0.05% défavorable sur chaque exécution
- **PnL** calculé en **net** (après frais + slippage)
- **Restauration** : Si le bot redémarre, la position ouverte est restaurée depuis SQLite

---

## 🏗️ Structure Complète du Projet

```text
suibot/
├── app/
│   ├── main.py                     # Point d'entrée Streamlit
│   ├── interface/                  # Front-end (Plotly dark mode)
│   │   ├── dashboard.py            # Tabs: Live, Backtest, Journal, Walk-Forward, Logs
│   │   ├── sidebar.py              # Contrôles et boutons
│   │   ├── charts.py               # Graphiques Plotly interactifs
│   │   └── components.py           # Métriques et cards UI
│   │
│   ├── trading/                    # Back-end métier (Core Logic)
│   │   ├── bot.py                  # Orchestrateur multithreadé (event-driven)
│   │   ├── signals.py              # [v2] Scoring pondéré 100pts + Regime filter
│   │   ├── market_regime.py        # [NOUVEAU] Filtre ADX/EMA/ATR (TREND/RANGE)
│   │   ├── trailing_stop.py        # [NOUVEAU] Break-even + ATR trailing
│   │   ├── decision_logger.py      # [NOUVEAU] Journal JSONL des décisions
│   │   ├── walk_forward.py         # [NOUVEAU] Walk-forward backtesting
│   │   ├── strategy.py             # Backtest classique
│   │   ├── risk_management.py      # Gardien du capital (Survival First)
│   │   ├── paper_wallet.py         # Simulation réaliste (fees + slippage)
│   │   └── real_exchange.py        # Pont CCXT → Binance API réelle
│   │
│   ├── data/
│   │   ├── market_data.py          # CCXT + cache + retry automatique
│   │   ├── indicators.py           # pandas_ta (EMA, RSI, ATR, ADX, MACD, BB)
│   │   └── database.py             # SQLite (trades, equity, backtests)
│   │
│   └── core/
│       ├── config.py               # Pydantic Settings (lecture .env)
│       ├── logger.py               # Loguru (rotations + buffer UI)
│       ├── utils.py                # Helpers (PnL, Drawdown, Sharpe...)
│       └── constants.py            # Constantes globales (fees, seuils...)
│
├── tests/
│   └── test_v2_modules.py          # [NOUVEAU] Tests unitaires v2 complets
│
├── logs/
│   ├── suibot.log                  # Log général (rotation quotidienne)
│   └── decisions.jsonl             # [NOUVEAU] Journal structuré des décisions
│
└── data/
    └── suibot.db                   # SQLite (trades, equity, backtests)
```

---

## 🛠️ Configuration Complète (`.env`)

| Variable | Type | Description | Défaut |
|---|---|---|---|
| `TRADING_MODE` | Enum | `PAPER` ou `REAL` | `PAPER` |
| `PAPER_INITIAL_BALANCE` | Float | Capital virtuel en USDT | `100.0` |
| `EXCHANGE_ID` | String | ID exchange CCXT | `binance` |
| `API_KEY` / `API_SECRET` | String | Clés API (mode REAL uniquement) | *vide* |
| `SYMBOL` | String | Paire tradée | `SUI/USDT` |
| `TIMEFRAME` | String | Unité de temps des bougies | `15m` |
| `EMA_PERIOD` | Int | Période EMA de référence | `50` |
| `TAKE_PROFIT_PCT` | Float | Take Profit en % | `3.0` |
| `STOP_LOSS_PCT` | Float | Stop Loss en % | `1.5` |
| `MAX_RISK_PER_TRADE_PCT` | Float | % du capital risqué par trade | `1.0` |
| `MAX_DAILY_TRADES` | Int | Trades max par jour | `5` |
| `MAX_CONSECUTIVE_LOSSES` | Int | Pertes d'affilée avant pause 4h | `3` |
| `MAX_DRAWDOWN_PCT` | Float | Chute globale avant arrêt total | `10.0` |
| `COOLDOWN_MINUTES` | Int | Délai minimum entre deux trades | `30` |

---

## 🚀 Installation & Lancement

```bash
# 1. Installer UV (gestionnaire de dépendances rapide)
irm https://astral.sh/uv/install.ps1 | iex  # Windows PowerShell
# curl -LsSf https://astral.sh/uv/install.sh | sh  # Linux / macOS

# 2. Cloner et installer
git clone https://github.com/suibot/suibot.git
cd suibot
make install  # = uv sync + cp .env.example .env

# 3. Lancer le Dashboard
make demo     # = uv run streamlit run app/main.py
# → http://localhost:8501
```

---

## 🧑‍💻 Commandes Développeur

```bash
make test          # Lancer les tests unitaires (pytest)
make lint          # Analyser le code (Ruff)
make format        # Formater automatiquement
make reset-paper   # Réinitialiser la base SQLite paper trading
make clean         # Nettoyer le cache Python
```

---

## ⚠️ Avertissements & Licence

- **Aucune garantie de profit** : les stratégies de trading comportent des risques de perte en capital.
- **Responsabilité** : coupures réseau, maintenances exchange, bugs API sont une réalité. Surveillez vos positions.
- **Commencez toujours en Paper Trading** pendant au moins 30 jours avant d'envisager le mode REAL.
- **Ne jamais activer les retraits** sur vos clés API Binance.

Licence **MIT** — Voir [LICENSE](LICENSE).

*Conçu pour l'apprentissage sérieux du trading algorithmique quantitatif.*
