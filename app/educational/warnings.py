"""
Avertissements de sécurité pour le mode trading réel.
Messages clairs sur les risques pour l'utilisateur débutant.
"""

from __future__ import annotations

# ─── Avertissements par contexte ────────────────────────────────

REAL_MODE_WARNINGS = [
    "⚠️ Le trading de cryptomonnaies comporte un risque de perte totale du capital investi.",
    "⚠️ Les performances passées ne garantissent pas les performances futures.",
    "⚠️ Ne jamais investir plus que ce que vous êtes prêt à perdre totalement.",
    "⚠️ Ce bot est un outil éducatif, pas un conseil en investissement.",
    "⚠️ Les cryptomonnaies sont des actifs très volatils et non régulés.",
    "⚠️ Commencez TOUJOURS par le mode Paper Trading pendant au minimum 30 jours.",
]

LEVERAGE_WARNINGS = {
    1: "✅ Levier x1 : Pas de levier. Mode sécurisé recommandé pour les débutants.",
    2: "⚠️ Levier x2 : Risques doublés. Une chute de 50% liquide votre position.",
    3: "🔴 Levier x3 : Risques triplés. Maximum autorisé. Réservé aux traders expérimentés.",
}

HIGH_VOLATILITY_WARNING = """
⚠️ **Volatilité élevée détectée**

Le marché est actuellement très volatile.
La probabilité de faux signaux est plus élevée.

**Recommandations :**
- Réduire la taille des positions
- Élargir le Stop Loss
- Attendre que la volatilité se calme
- Ou ne pas trader du tout
"""

DRAWDOWN_WARNING = """
🔴 **Drawdown important détecté**

Votre portefeuille a perdu {drawdown:.1f}% depuis son pic.

**Que faire :**
1. Arrêtez de trader immédiatement
2. Analysez ce qui s'est passé
3. Vérifiez votre stratégie
4. Reprenez seulement après analyse complète

**Rappel :** Pour récupérer une perte de {drawdown:.0f}%, 
vous avez besoin d'un gain de {recovery:.0f}%.
"""

REAL_MODE_CONFIRMATION_TEXT = """
🔴 **ATTENTION : Vous activez le mode TRADING RÉEL**

En mode réel, le bot utilisera de vraies clés API et exécutera
de vraies transactions avec votre argent réel.

**Avant de continuer, confirmez que vous :**

✅ Avez testé le bot en mode Paper Trading au moins 30 jours
✅ Comprenez que vous pouvez perdre tout votre capital
✅ N'investissez que de l'argent que vous pouvez perdre
✅ Avez lu et compris le GUIDE_DEBUTANT.md
✅ Avez configuré vos clés API avec les bonnes permissions
✅ N'avez PAS activé les droits de retrait sur vos clés API

**Permissions API requises :**
- ✅ Lecture du compte
- ✅ Trading Spot
- ❌ Retrait (JAMAIS activer)
"""

PSYCHOLOGIE_TIPS = [
    {
        "title": "🧠 Ne pas trader sous l'émotion",
        "tip": "Si tu es stressé, énervé ou euphorique, ferme le bot. "
               "Les décisions émotionnelles détruisent les portfolios.",
    },
    {
        "title": "📅 Respecter le plan",
        "tip": "Le bot a été configuré avec une stratégie. "
               "Ne change pas les paramètres après chaque trade perdant.",
    },
    {
        "title": "💸 La taille des positions",
        "tip": "Avec 1% de risque par trade et 10 pertes consécutives, "
               "il reste encore 90% du capital. La survie avant tout.",
    },
    {
        "title": "⏰ La patience",
        "tip": "Une stratégie efficace peut avoir des semaines négatives. "
               "Juge la performance sur 3-6 mois minimum.",
    },
    {
        "title": "📊 Tenir un journal",
        "tip": "Note chaque trade et tes émotions. "
               "Avec le temps, tu identifieras tes erreurs récurrentes.",
    },
]


def get_drawdown_warning(drawdown_pct: float) -> str:
    """Génère un avertissement de drawdown avec calcul de recovery."""
    recovery = (drawdown_pct / (100 - drawdown_pct)) * 100 if drawdown_pct < 100 else float("inf")
    return DRAWDOWN_WARNING.format(drawdown=drawdown_pct, recovery=recovery)


def get_leverage_warning(leverage: int) -> str:
    """Retourne l'avertissement approprié pour le niveau de levier."""
    return LEVERAGE_WARNINGS.get(leverage, f"⚠️ Levier x{leverage} : Risques élevés")
