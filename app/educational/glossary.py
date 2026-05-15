"""
Glossaire de trading pour l'interface pédagogique.
Explications simples des concepts de trading crypto.
"""

from __future__ import annotations

# ─── Glossaire complet ───────────────────────────────────────────
GLOSSARY: dict[str, dict] = {
    "Stop Loss": {
        "emoji": "🛑",
        "short": "Ordre automatique qui vend si le prix chute trop",
        "long": """
**Le Stop Loss (SL)** est ton filet de sécurité.

C'est un ordre automatique qui vend ta position si le prix descend
en dessous d'un certain seuil, limitant ainsi ta perte maximale.

**Exemple :** Tu achètes SUI à 1.00 USDT avec un SL à -1.5%.
Si le prix descend à 0.985 USDT, le bot vend automatiquement.
Ta perte maximale est donc de 1.5% (avant frais).

**Pourquoi c'est essentiel :**
- Sans SL, une chute de 50% peut effacer tout ton capital
- Le SL te permet de dormir tranquille
- C'est la règle n°1 de tout trader professionnel

⚠️ Ne jamais trader sans Stop Loss !
        """,
        "category": "Gestion du risque",
    },
    "Take Profit": {
        "emoji": "🎯",
        "short": "Ordre automatique qui vend quand l'objectif de gain est atteint",
        "long": """
**Le Take Profit (TP)** fixe ton objectif de gain.

Quand le prix atteint ton objectif, le bot vend automatiquement
et sécurise ton profit. Sans TP, la greed (avidité) peut te faire
rater le bon moment de vente.

**Exemple :** Tu achètes SUI à 1.00 USDT avec un TP à +3%.
Si le prix monte à 1.03 USDT, le bot vend et tu encaisses +3%.

**Conseils :**
- Ton TP doit être au minimum 2x ton SL (ratio R/R)
- Un TP à 3% avec un SL à 1.5% = ratio R/R de 2
- Plus le ratio R/R est élevé, moins tu as besoin d'avoir raison souvent
        """,
        "category": "Gestion du risque",
    },
    "EMA 50": {
        "emoji": "📈",
        "short": "Moyenne mobile exponentielle sur 50 périodes - indicateur de tendance",
        "long": """
**L'EMA 50** (Exponential Moving Average) est une moyenne des 50 derniers prix
qui donne plus de poids aux prix récents.

**À quoi sert-elle :**
- Identifier la tendance principale (haussière ou baissière)
- Prix au-dessus de l'EMA = tendance haussière ✅
- Prix en dessous de l'EMA = tendance baissière ❌

**Stratégie Pullback :**
Quand le prix est en tendance haussière et revient "toucher" l'EMA,
c'est souvent une opportunité d'achat. Les gros acteurs rachètent
sur la moyenne mobile.

**Pourquoi 50 périodes ?**
C'est un consensus parmi les traders institutionnels.
En 15 minutes, 50 bougies = 12.5 heures de données.
        """,
        "category": "Indicateurs",
    },
    "Pullback": {
        "emoji": "🔄",
        "short": "Recul temporaire du prix dans une tendance haussière",
        "long": """
**Un Pullback** est une correction temporaire du prix dans une tendance.

Dans une tendance haussière, le prix ne monte pas en ligne droite.
Il avance, recule un peu (pullback), puis repart à la hausse.

**Pourquoi trader les pullbacks ?**
- Prix de rentrée plus avantageux
- Risque limité (le prix vient de se "recalibrer")
- Tendance principale toujours favorable

**Notre stratégie :**
1. Prix en hausse (au-dessus de l'EMA 50)
2. Prix recule vers l'EMA 50
3. Bougie haussière de confirmation
4. → ENTRÉE en position LONG
        """,
        "category": "Stratégie",
    },
    "Levier": {
        "emoji": "⚡",
        "short": "Multiplicateur de position (risque × levier)",
        "long": """
**Le Levier** multiplie ta position (et tes risques !) par un facteur.

**Exemple avec 100 USDT et levier x2 :**
- Tu contrôles 200 USDT de crypto
- Si ça monte de 3% → tu gagnes 6% (6 USDT)
- Si ça descend de 3% → tu perds 6% (6 USDT)

**⚠️ DANGER pour les débutants :**
- Avec x10 de levier, une baisse de 10% = LIQUIDATION totale
- Tu perds tout ton capital instantanément

**Ce bot limite le levier à x3 maximum.**
Pour les débutants, rester à x1 (pas de levier) est fortement recommandé.

Le levier amplifie AUTANT les gains que les pertes.
        """,
        "category": "Risque",
    },
    "Paper Trading": {
        "emoji": "📄",
        "short": "Simulation de trading avec de l'argent fictif",
        "long": """
**Le Paper Trading** (trading sur papier) te permet de pratiquer
sans risquer de vrai argent.

**Avantages :**
- Apprendre sans risque financier
- Tester ta stratégie sur les vrais prix du marché
- Comprendre le comportement du bot avant de risquer de l'argent réel

**Comment ça fonctionne :**
- Tu démarres avec un capital fictif (ex: 100 USDT)
- Le bot utilise les vrais prix du marché
- Les trades sont simulés avec frais réels (0.1%) et slippage
- Tu vois exactement ce qui se passerait en mode réel

**Recommandation :**
Trader en PAPER au minimum 30 jours avant de passer en mode réel.
Si tu n'es pas profitable en PAPER, tu ne le seras pas en réel.
        """,
        "category": "Mode de trading",
    },
    "PnL": {
        "emoji": "💰",
        "short": "Profit and Loss - Gain ou perte en USDT",
        "long": """
**PnL** = Profit and Loss (Profit et Perte)

C'est simplement combien tu as gagné ou perdu sur un trade.

**Types de PnL :**
- **PnL réalisé** : Calculé après la clôture d'un trade
- **PnL non réalisé** : Valeur actuelle d'une position ouverte

**Exemple :**
- Achat : 50 SUI à 1.00 USDT = 50 USDT investi
- Vente : 50 SUI à 1.03 USDT = 51.50 USDT récupéré
- PnL brut = +1.50 USDT
- Frais (2 × 0.1%) = -0.10 USDT
- PnL net = +1.40 USDT (+2.80%)

**Important :** Les frais réduisent toujours le PnL final.
        """,
        "category": "Métriques",
    },
    "Drawdown": {
        "emoji": "📉",
        "short": "Perte maximale depuis un pic de portefeuille",
        "long": """
**Le Drawdown** mesure la pire perte subie par ton portefeuille
depuis son dernier point haut.

**Exemple :**
- Portefeuille = 100 USDT
- Monte à 120 USDT (pic)
- Descend à 96 USDT
- Drawdown = (120 - 96) / 120 = 20%

**Pourquoi c'est important :**
Un drawdown de 20% nécessite un gain de 25% pour revenir au pic !
Un drawdown de 50% nécessite un gain de 100% !

**Ce bot arrête de trader si le drawdown dépasse 10%.**
C'est une protection automatique du capital.
        """,
        "category": "Métriques",
    },
    "Winrate": {
        "emoji": "🎯",
        "short": "Pourcentage de trades gagnants",
        "long": """
**Le Winrate** est le pourcentage de trades qui finissent en profit.

**Attention :** Un bon Winrate n'est pas tout !

**Exemple 1 - Winrate 70% mais non profitable :**
- 7 trades gagnants à +1% = +7%
- 3 trades perdants à -5% = -15%
- Bilan : -8% 😱

**Exemple 2 - Winrate 40% mais profitable :**
- 4 trades gagnants à +6% = +24%
- 6 trades perdants à -1.5% = -9%
- Bilan : +15% ✅

**Ce qui compte vraiment :** Le Profit Factor
(Gains totaux / Pertes totales). > 1.5 = bon système.

Notre stratégie vise : Winrate 45-55% + Profit Factor > 1.8
(grâce au ratio R/R de 2:1 - TP 3% / SL 1.5%)
        """,
        "category": "Métriques",
    },
    "ROI": {
        "emoji": "📊",
        "short": "Return on Investment - Retour sur investissement",
        "long": """
**ROI** = Return On Investment (Retour sur Investissement)

C'est la performance totale de ton portefeuille depuis le début.

**Calcul :**
ROI = (Valeur finale - Valeur initiale) / Valeur initiale × 100

**Exemple :**
- Capital initial : 100 USDT
- Capital actuel : 115 USDT
- ROI = (115 - 100) / 100 × 100 = +15%

**Objectifs réalistes :**
- 3-5% par mois = excellent pour un petit capital
- 30-60% par an = performance de classe mondiale
- Méfiez-vous des promesses de 100%+ par mois !
        """,
        "category": "Métriques",
    },
    "Volume": {
        "emoji": "📊",
        "short": "Quantité de crypto échangée sur une période",
        "long": """
**Le Volume** est la quantité totale de crypto achetée et vendue
sur une période donnée (ici, sur une bougie 15m).

**Pourquoi c'est important :**
- Volume élevé = beaucoup d'acteurs sur le marché = signal fiable
- Volume faible = peu d'acteurs = faux signaux possibles

**Filtre de notre stratégie :**
Le bot n'entre en position QUE si le volume est au moins
1.5x supérieur à la moyenne des 20 dernières bougies.

Cela filtre les faux signaux qui se produisent souvent
en période de faible activité (nuit, week-end).
        """,
        "category": "Indicateurs",
    },
    "ATR": {
        "emoji": "📏",
        "short": "Average True Range - Mesure de la volatilité",
        "long": """
**L'ATR** (Average True Range) mesure la volatilité du marché.

Il calcule la range moyenne des dernières 14 bougies.

**Utilisation :**
- ATR élevé = marché volatil = SL plus large nécessaire
- ATR faible = marché calme = signaux plus fiables

**Ce bot utilise l'ATR pour :**
- Filtrer les signaux en période de forte volatilité (ATR > 3%)
- Vous informer des conditions de marché actuelles

**Conseil :**
En période de forte volatilité (news importantes, etc.),
préférez rester en dehors du marché.
        """,
        "category": "Indicateurs",
    },
    "Slippage": {
        "emoji": "🎢",
        "short": "Différence entre le prix souhaité et le prix réel d'exécution",
        "long": """
**Le Slippage** est la différence entre le prix auquel tu voulais
acheter/vendre et le prix réel d'exécution.

**Pourquoi ça arrive :**
Les marchés bougent constamment. Le temps que ton ordre soit
transmis à l'exchange et exécuté, le prix peut avoir changé.

**Exemple :**
- Tu places un ordre au marché à 1.000 USDT
- Exécuté à 1.0005 USDT (slippage de 0.05%)

**Dans le paper trading :**
Ce bot simule un slippage de 0.05% pour être réaliste.
C'est ce que tu peux attendre sur Binance pour SUI/USDT.

**Comment minimiser le slippage :**
- Trader des paires avec beaucoup de liquidité
- Éviter les ordres trop grands
- Utiliser des ordres limites (pas disponible dans ce bot)
        """,
        "category": "Concepts",
    },
    "Ratio R/R": {
        "emoji": "⚖️",
        "short": "Ratio Risque/Récompense - Combien tu peux gagner vs perdre",
        "long": """
**Le Ratio Risque/Récompense (R/R)** compare ton gain potentiel
à ta perte maximale sur un trade.

**Calcul :** R/R = Take Profit / Stop Loss

**Exemple avec notre stratégie :**
- SL = 1.5% → risque de perdre 1.5%
- TP = 3.0% → potentiel de gagner 3.0%
- Ratio R/R = 3.0 / 1.5 = **2:1**

**Que signifie R/R 2:1 :**
Même si tu as raison seulement 40% du temps, tu es profitable !
- 4 trades gagnants × 3% = +12%
- 6 trades perdants × 1.5% = -9%
- **Bilan : +3% profitable** ✅

**Règle d'or :** Toujours viser un R/R d'au moins 1.5:1.
        """,
        "category": "Gestion du risque",
    },
}


def get_all_terms() -> list[str]:
    """Retourne la liste de tous les termes du glossaire."""
    return sorted(GLOSSARY.keys())


def get_by_category(category: str) -> dict[str, dict]:
    """Retourne tous les termes d'une catégorie."""
    return {
        term: data
        for term, data in GLOSSARY.items()
        if data.get("category") == category
    }


def get_categories() -> list[str]:
    """Retourne les catégories disponibles."""
    categories = set(data.get("category", "Autre") for data in GLOSSARY.values())
    return sorted(categories)


def get_tooltip(term: str) -> str:
    """Retourne le texte court pour un tooltip."""
    if term in GLOSSARY:
        data = GLOSSARY[term]
        return f"{data['emoji']} **{term}** : {data['short']}"
    return ""
