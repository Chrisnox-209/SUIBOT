# 📖 Guide du Débutant — SUIBot

> Ce guide est écrit pour quelqu'un qui n'a jamais fait de trading algorithmique.
> Lisez-le entièrement avant de commencer. ça prend 15 minutes et peut vous éviter de perdre de l'argent.

---

## 🎯 Ce que fait ce bot

SUIBot est un **programme informatique** qui analyse automatiquement le prix de la crypto SUI
et décide d'acheter ou vendre selon une stratégie prédéfinie.

Il ne fait **pas** de miracles. Il ne peut **pas** prédire l'avenir.
C'est un outil d'apprentissage du trading algorithmique.

---

## 📦 1. Installation

### Étape 1 : Installer UV (gestionnaire de paquets Python)

**Windows :**
Ouvrir PowerShell et exécuter :
```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS/Linux :**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Vérifier l'installation :
```bash
uv --version
```

### Étape 2 : Télécharger le projet

```bash
git clone https://github.com/suibot/suibot.git
cd suibot
```

### Étape 3 : Installer les dépendances

```bash
make install
```

Cette commande installe Python, toutes les bibliothèques et crée le fichier `.env`.

---

## 🚀 2. Lancement en mode simulation

### La commande magique :
```bash
make demo
```

L'interface s'ouvre dans votre navigateur sur `http://localhost:8501`.

> 💡 **Bon à savoir** : Le "mode demo" (Paper Trading) utilise les vrais prix
> du marché mais avec de l'argent fictif. Vous ne risquez rien !

---

## 🎮 3. Comprendre l'interface

### La Sidebar (menu à gauche)

C'est ici que vous configurez tout :

| Réglage | Explication |
|---------|-------------|
| **Mode** | PAPER = fictif (défaut), REAL = vrai argent |
| **Timeframe** | Durée d'une bougie (15m recommandé) |
| **EMA** | Période de la moyenne mobile (50 recommandé) |
| **Take Profit** | Objectif de gain en % (3% recommandé) |
| **Stop Loss** | Perte maximale acceptée en % (1.5% recommandé) |
| **Risque** | % du capital risqué par trade (1% recommandé) |
| **Levier** | Multiplicateur de position (1 = pas de levier, débutants) |

### Les boutons de contrôle

- **▶️ START** : Démarre le bot (il analysera le marché automatiquement)
- **⏹ STOP** : Arrête le bot proprement
- **🚨 PANIC SELL** : Vend immédiatement si vous paniquez

### Le dashboard (onglets principaux)

1. **📊 Trading Live** : Graphique en temps réel, métriques, position active
2. **🔬 Backtesting** : Tester la stratégie sur l'historique
3. **📜 Historique** : Tous vos trades passés
4. **📚 Éducation** : Glossaire, conseils, FAQ
5. **🖥️ Logs** : Journal technique du bot

---

## 📄 4. Paper Trading — Guide pratique

### Démarrer votre premier paper trade

1. Lancer `make demo`
2. Dans la sidebar :
   - Mode = PAPER ✅
   - Capital initial = 100 USDT
   - Garder tous les paramètres par défaut
3. Cliquer sur **▶️ START**
4. Attendre... Le bot analysera chaque bougie de 15 minutes
5. Observer les logs (onglet "Logs") pour comprendre ce qu'il fait

### Interpréter les résultats

**ROI (Retour sur investissement)**
- > 0% = vous êtes rentable ✅
- < 0% = vous perdez ❌

**Winrate (Taux de réussite)**
- Un winrate de 50% avec un ratio R/R 2:1 = rentable
- Ne cherchez pas un winrate de 100%, c'est impossible

**Drawdown (Perte depuis le pic)**
- < 5% = excellent
- 5-10% = acceptable
- > 15% = révisez votre stratégie

### Combien de temps paper trader ?

**Minimum 30 jours.** Point final.

Si vous n'êtes pas rentable après 30 jours en paper, vous ne le serez pas en réel.

---

## 💰 5. Trading réel — Uniquement si vous êtes prêt

### ⚠️ Lisez ceci avant tout

Le trading réel vous fera perdre de l'argent au départ. C'est normal.
Même les traders professionnels ont des périodes de pertes.

**Ne jamais investir :**
- Votre loyer, nourriture, ou argent de survie
- De l'argent que vous devez rembourser
- Plus que ce que vous pouvez perdre totalement

**Règle d'or :** Si perdre cette somme vous empêcherait de dormir, n'investissez pas.

### Configurer les clés API Binance

1. Créer un compte sur [Binance](https://www.binance.com)
2. Aller dans Profil → Gestion API
3. Cliquer "Créer une clé API"
4. Choisir "Système généré"
5. Activer **uniquement** :
   - ✅ Activer la lecture
   - ✅ Activer le trading Spot & Margin
   - ❌ Ne PAS activer : Retrait, Futures, Options
6. Copier la clé et le secret dans votre fichier `.env`

```env
API_KEY=votre_cle_ici
API_SECRET=votre_secret_ici
TRADING_MODE=REAL
```

### Lancer en mode réel

```bash
make real
```

Dans l'interface :
1. Changer le mode en "REAL 🔴"
2. Cocher "Je comprends les risques..."
3. Cliquer START

---

## 🔬 6. Backtesting — Tester l'historique

Le backtesting vous permet de voir comment la stratégie aurait performé
sur les 30 derniers jours.

**Comment utiliser :**
1. Aller dans l'onglet "🔬 Backtesting"
2. Choisir :
   - Période : 30 jours (minimum)
   - Capital : 100 USDT
   - Garder EMA 50, TP 3%, SL 1.5%
3. Cliquer "🚀 Lancer le Backtest"

**Interpréter les résultats :**

| Métrique | Mauvais | Acceptable | Bon |
|----------|---------|------------|-----|
| ROI | < 0% | 0-5% | > 5% |
| Winrate | < 35% | 35-50% | > 50% |
| Profit Factor | < 1 | 1-1.5 | > 1.5 |
| Max Drawdown | > 20% | 10-20% | < 10% |
| Sharpe Ratio | < 0.5 | 0.5-1 | > 1 |

> ⚠️ **Attention au biais de survivant** : De bons résultats en backtest
> ne garantissent pas de bons résultats futurs !

---

## 🧠 7. Comprendre la stratégie

### EMA 50 Pullback — Expliquée simplement

Imaginez une grande autoroute (l'EMA 50) sur laquelle roulait votre voiture (le prix).

La voiture sort de l'autoroute (le prix baisse un peu) puis revient dessus.
Le moment où elle revient sur l'autoroute = le pullback = notre signal d'achat.

**Pourquoi ça marche :**
Les grands acteurs du marché (institutions) achètent sur les moyennes mobiles.
Quand le prix revient sur l'EMA 50, ils rachètent → le prix repart à la hausse.

**Pourquoi le bot attend la clôture de bougie :**
```
⏰ 14h00 - Bougie 15m s'ouvre
  Le prix descend vers l'EMA...
  Le prix remonte...
  Le prix dépasse l'EMA...
⏰ 14h15 - Bougie 15m SE CLÔTURE
  → Le bot analyse MAINTENANT
  → La bougie est confirmée haussière
  → Le volume est vérifié
  → Signal LONG généré ✅
```

Si le bot analysait pendant la bougie, il prendrait des décisions sur des données
incomplètes = faux signaux = pertes.

---

## ⚠️ 8. Risques et erreurs fréquentes

### ❌ Erreurs fréquentes des débutants

**1. Changer les paramètres après chaque perte**
→ Une stratégie a besoin de temps. Jugez sur 50+ trades, pas sur 5.

**2. Trop de levier**
→ Avec x10 de levier, -10% = tout perdre. Rester à x1 pour débuter.

**3. Passer en réel trop vite**
→ 30 jours de paper trading minimum. Ce n'est pas négociable.

**4. Investir trop**
→ Commencer avec 50-100€ maximum. Vous n'êtes pas encore expert.

**5. Regarder trop souvent**
→ Un trade 15m peut prendre des heures. Vérifiez 2-3 fois par jour max.

**6. FOMO (Fear Of Missing Out)**
→ "Le prix monte, je dois acheter maintenant !" = recette du désastre.

**7. Pas de Stop Loss**
→ Sans SL, une chute de 50% peut tout détruire. Le SL est obligatoire.

### 🔴 Risques réels du trading crypto

- **Volatilité extrême** : -30% en une journée est possible
- **Exchange hack** : Utiliser seulement les fonds nécessaires
- **Bug du bot** : Toujours surveiller même avec un bot automatique
- **Problèmes réseau** : L'ordre peut ne pas s'exécuter
- **Flash crash** : Le SL peut s'exécuter à un prix très bas

---

## 💡 9. Conseils avec un petit capital (100€)

### Ce qui est réaliste avec 100€

Avec 100€ et 1% de risque par trade :
- Risque par trade : 1€
- Gain potentiel par trade (3% TP) : 3€ sur la position

Si vous faites 2 trades par semaine avec 55% de winrate :
- **Mensuel estimé : +3 à +8%**
- **Annuel estimé : +40 à +100%** (si tout va bien)

Soyez réaliste. Les "100% par mois" n'existent pas légalement.

### Optimiser un petit capital

1. **Minimiser les frais** : 2 × 0.1% = 0.2% par trade
   Avec 100€ et 10 trades/mois = 0.20€ de frais
   Peu d'impact à ce niveau

2. **Patience** : Avec 1 trade tous les 2-3 jours, vous construisez des habitudes saines

3. **Réinvestir** : Laissez les gains composter. 100€ → 200€ → 400€ avec le temps

4. **Apprendre** : Chaque trade est une leçon. Tenez un journal.

---

## 🧘 10. Psychologie du trading

C'est la partie la plus importante et la moins connue des débutants.

### Les émotions = l'ennemi du trader

**Greed (Avidité)**
→ "Je vais augmenter le TP parce que ça monte fort !"
→ Résultat : vous ratez la sortie et perdez les gains

**Fear (Peur)**
→ "Je ferme en avance parce que j'ai peur de perdre"
→ Résultat : vous n'atteignez jamais vos TPs

**FOMO**
→ "Je rentre maintenant même sans signal parce que ça monte !"
→ Résultat : vous achetez au sommet

**Revenge Trading**
→ "Je vais récupérer ma perte avec un gros trade !"
→ Résultat : vous doublez la perte

### La solution : le process

- Configurer le bot avec une stratégie claire
- Laisser le bot travailler
- Ne pas interferer sous l'émotion
- Analyser après 50 trades, pas après 5

### Quand arrêter de trader

- Vous êtes stressé ou anxieux
- Vous avez perdu 3 trades de suite
- Vous êtes euphorique après des gains
- C'est votre heure de sommeil
- Vous pensez à autre chose

---

## 🆘 11. Résolution de problèmes

### Le bot ne démarre pas
```
Erreur : ModuleNotFoundError
Solution : make install
```

```
Erreur : ValidationError config
Solution : Vérifier .env - format des paramètres
```

### Pas de données de marché
```
Problème : Graphique vide
Solution : Vérifier connexion internet
           L'exchange Binance peut être temporairement inaccessible
```

### Erreur API en mode réel
```
Erreur : AuthenticationError
Solution : Vérifier que API_KEY et API_SECRET sont corrects dans .env
           Vérifier que les permissions API sont correctes (Trading Spot)
```

```
Erreur : InsufficientFunds
Solution : Votre solde USDT réel est insuffisant
           Réduire la taille de position ou recharger le compte
```

### Le bot ne prend pas de trades
C'est normal ! La stratégie est sélective.
Elle attend que TOUTES les conditions soient remplies.
En 15m, un signal peut venir toutes les 2-12 heures.

---

## 📞 Support

- **Documentation** : README.md
- **Logs** : Onglet "Logs" de l'interface, ou `logs/suibot.log`
- **Reset paper** : `make reset-paper`

---

*"Un bon trader ne cherche pas à avoir toujours raison. Il cherche à perdre peu quand il a tort et gagner beaucoup quand il a raison."*

---

⚠️ **Rappel final** : Ce guide et ce bot sont à des fins éducatives.
Ne risquez jamais d'argent que vous ne pouvez pas vous permettre de perdre.
