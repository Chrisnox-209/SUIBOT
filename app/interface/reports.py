from __future__ import annotations
import pandas as pd
from app.trading.strategy import BacktestResult

def generate_backtest_markdown_report(result: BacktestResult) -> str:
    """Génère un rapport Markdown complet du backtest."""
    
    # Évaluation de la performance
    pf = result.profit_factor
    if pf > 1.5:
        pf_eval = "Excellent (Stratégie très robuste)"
    elif pf > 1.0:
        pf_eval = "Acceptable (Stratégie profitable mais perfectible)"
    else:
        pf_eval = "Insuffisant (Stratégie perdante)"
        
    dd = result.max_drawdown
    if dd < 10:
        dd_eval = "Excellent (Risque très bien maîtrisé)"
    elif dd < 20:
        dd_eval = "Acceptable (Risque modéré)"
    else:
        dd_eval = "Dangereux (Risque de perte en capital élevé)"
        
    sr = result.sharpe_ratio
    if sr > 1.0:
        sr_eval = "Excellent (Très bon rapport rendement/risque)"
    elif sr > 0.5:
        sr_eval = "Moyen (Rapport rendement/risque acceptable)"
    else:
        sr_eval = "Faible (Le rendement ne justifie pas le risque pris)"

    # Sécurisation des accès
    params = result.params if result.params is not None else {}
    
    # Génération du Markdown
    md = f"""# Rapport de Backtest SUIBot v2

**Généré le :** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}

## 1. Paramètres de la Stratégie

- **Paire tradée :** {result.symbol}
- **Timeframe :** {result.timeframe}
- **Période testée :** {result.days} jours (du {result.start_date} au {result.end_date})
- **Capital initial :** {result.initial_balance:.2f} USDT
- **Capital final :** {result.final_balance:.2f} USDT

**📈 1. Régime TREND**
- ADX Min : {params.get('trend_adx_min', 'N/A')}
- Pente EMA Min : {params.get('trend_ema_slope_min', 'N/A')}
- Buffer Pullback : {params.get('trend_pullback_buffer', 'N/A')}
- Score Min TREND : {params.get('trend_min_score', 'N/A')}

**⚪ 2. Régime RANGE**
- ADX Max : {params.get('range_adx_max', 'N/A')}
- RSI Buy Level : {params.get('range_rsi_buy', 'N/A')}
- RSI Exit Level : {params.get('range_rsi_sell', 'N/A')}
- Score Min RANGE : {params.get('range_min_score', 'N/A')}

**⛔ 3. Zone NO_TRADE / Chaos**
- ADX NoTrade : {params.get('no_trade_adx_low', 'N/A')} - {params.get('no_trade_adx_high', 'N/A')}
- Chaos ATR Max : {params.get('chaos_atr_max', 'N/A')}%

**🎯 4. Risk / Reward System**
- Risque/trade (%) : {params.get('risk_pct', 'N/A')}
- Facteurs SL / RR (RANGE) : x{params.get('range_sl_factor', 'N/A')} / x{params.get('range_rr_factor', 'N/A')}
- Agressivité (Filtre) : {params.get('agressivity', '20')}/100
- Frais / Slippage : {params.get('fee_pct', 'N/A')}% / {params.get('slippage_pct', 'N/A')}%

---

## 2. Résultats Globaux (KPIs)

- **ROI Total :** {result.total_roi_pct:+.2f}%
- **CAGR :** {result.cagr:+.2f}%
- **Winrate :** {result.winrate:.1f}%
- **Profit Factor :** {result.profit_factor:.2f}
- **Max Drawdown :** -{result.max_drawdown:.1f}%
- **Ratio de Sharpe :** {result.sharpe_ratio:.2f}
- **Ratio de Calmar :** {result.calmar_ratio:.2f}
- **Expectancy (Gain Moyen/Trade) :** {result.expectancy:+.2f} USDT

---

## 3. Statistiques des Trades

- **Total Trades :** {result.total_trades}
- **Trades Gagnants :** {result.winning_trades}
- **Trades Perdants :** {result.losing_trades}
- **Gain moyen par trade gagnant :** +{result.avg_win:.2f} USDT
- **Perte moyenne par trade perdant :** {result.avg_loss:.2f} USDT
- **Meilleur Trade :** +{result.best_trade:.2f} USDT
- **Pire Trade :** {result.worst_trade:.2f} USDT
- **Frais totaux payés (estimés) :** {result.total_fees:.2f} USDT

---


## 4. Interprétation des Résultats

Cette section analyse mathématiquement la performance de votre stratégie sur la période donnée.

### Profit Factor: {result.profit_factor:.2f} -> {pf_eval}
Le Profit Factor mesure la somme de vos gains divisée par la somme de vos pertes. Un ratio supérieur à 1 signifie que vous gagnez plus que vous ne perdez. Les professionnels visent généralement un Profit Factor > 1.5.

### Max Drawdown: -{result.max_drawdown:.1f}% -> {dd_eval}
Le Drawdown mesure la plus grande chute de votre capital depuis son point le plus haut. Il indique le niveau de "douleur" psychologique que vous auriez subi. Maintenir un drawdown sous les 10% est vital pour la survie à long terme.

### Ratio de Sharpe: {result.sharpe_ratio:.2f} -> {sr_eval}
Le Ratio de Sharpe pénalise les stratégies très volatiles. Il montre si votre rendement est dû à des décisions intelligentes ou à une prise de risque excessive. Plus il est élevé, mieux c'est.

---
*Ce rapport a été généré automatiquement par SUIBot v2.*
*Rappel : Les performances passées ne préjugent pas des performances futures. N'investissez que l'argent que vous êtes prêt à perdre.*
"""
    # Génération de la section Régime
    reg_md = "## 4. Analyse par Régime\n\n"
    regime_stats = result.regime_stats if result.regime_stats is not None else {}
    for reg in ["TREND", "RANGE"]:
        stats = regime_stats.get(reg, {})
        if stats:
            reg_md += f"### {reg}\n"
            reg_md += f"- **Nombre de trades :** {stats['total']}\n"
            reg_md += f"- **Winrate :** {stats['winrate']:.1f}%\n"
            reg_md += f"- **Profit Factor :** {stats['profit_factor']:.2f}\n"
            reg_md += f"- **Expectancy :** {stats['expectancy']:.2f} USDT\n\n"

    md = md.replace("## 4. Interprétation des Résultats", f"{reg_md}---\n\n## 5. Interprétation des Résultats")

    return md


def generate_full_html_report(result: BacktestResult, fig) -> str:
    """Génère une page HTML autonome contenant tout le rapport (KPIs, Graphiques, Texte)."""
    
    # Évaluation de la performance
    pf = result.profit_factor
    pf_eval = "Excellent (Stratégie très robuste)" if pf > 1.5 else "Acceptable (Stratégie profitable mais perfectible)" if pf > 1.0 else "Insuffisant (Stratégie perdante)"
    pf_color = "green" if pf > 1.5 else "orange" if pf > 1.0 else "red"
        
    dd = result.max_drawdown
    dd_eval = "Excellent (Risque très bien maîtrisé)" if dd < 10 else "Acceptable (Risque modéré)" if dd < 20 else "Dangereux (Risque de perte en capital élevé)"
    dd_color = "green" if dd < 10 else "orange" if dd < 20 else "red"
        
    sr = result.sharpe_ratio
    sr_eval = "Excellent (Très bon rapport rendement/risque)" if sr > 1.0 else "Moyen (Rapport rendement/risque acceptable)" if sr > 0.5 else "Faible (Le rendement ne justifie pas le risque pris)"
    sr_color = "green" if sr > 1.0 else "orange" if sr > 0.5 else "red"

    # Sécurisation des accès
    params = result.params if result.params is not None else {}

    # Graphique HTML
    graph_html = fig.to_html(full_html=False, include_plotlyjs='cdn')

    # Génération du HTML des régimes
    reg_html = ""
    regime_stats = result.regime_stats if result.regime_stats is not None else {}
    for reg in ["TREND", "RANGE"]:
        if reg in regime_stats:
            stats = regime_stats[reg]
            reg_html += f'''
            <div style="flex: 1; background: #334155; padding: 15px; border-radius: 8px;">
                <h3 style="margin-top:0; border-bottom: none;">{reg}</h3>
                <ul style="list-style-type: none; padding-left: 0; margin-bottom: 0;">
                    <li><strong>Trades :</strong> {stats['total']}</li>
                    <li><strong>Winrate :</strong> {stats['winrate']:.1f}%</li>
                    <li><strong>Profit Factor :</strong> {stats['profit_factor']:.2f}</li>
                    <li><strong>Expectancy :</strong> {stats['expectancy']:.2f} $</li>
                    <li><strong>Durée Moy. :</strong> {stats.get('avg_duration', 0):.1f}h</li>
                </ul>
            </div>
            '''

    # Séparation du CSS pour éviter les bugs de f-string braces
    style_css = """
    <style>
        body { font-family: 'Inter', sans-serif; background-color: #0F172A; color: #E2E8F0; margin: 0; padding: 40px; }
        h1, h2, h3 { color: #F8FAFC; border-bottom: 1px solid #1E293B; padding-bottom: 10px; }
        .kpi-container { display: flex; flex-wrap: wrap; gap: 20px; margin-bottom: 30px; }
        .kpi-card { background: #1E293B; border-radius: 8px; padding: 20px; flex: 1; min-width: 150px; text-align: center; border: 1px solid #334155; }
        .kpi-value { font-size: 24px; font-weight: bold; margin-top: 10px; }
        .kpi-label { font-size: 14px; color: #94A3B8; }
        .positive { color: #10B981; }
        .negative { color: #EF4444; }
        .section { background: #1E293B; border-radius: 8px; padding: 20px; margin-bottom: 30px; border: 1px solid #334155; }
        ul { line-height: 1.6; color: #CBD5E1; }
        .eval-badge { display: inline-block; padding: 4px 8px; border-radius: 4px; font-size: 12px; font-weight: bold; margin-left: 10px; }
        .bg-green { background: rgba(16, 185, 129, 0.2); color: #10B981; border: 1px solid #10B981; }
        .bg-orange { background: rgba(245, 158, 11, 0.2); color: #F59E0B; border: 1px solid #F59E0B; }
        .bg-red { background: rgba(239, 68, 68, 0.2); color: #EF4444; border: 1px solid #EF4444; }
    </style>
    """

    # Construction du body
    now_str = pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')
    roi_class = "positive" if result.total_roi_pct >= 0 else "negative"
    
    html_body = f"""
    <body>
        <h1>🤖 SUIBot v2 — Résultats du Backtest</h1>
        <p style="color: #94A3B8;">Période : {result.days} jours | Paire : {result.symbol} | Timeframe : {result.timeframe} | Généré le : {now_str}</p>

        <h2>📊 KPIs Principaux</h2>
        <div class="kpi-container">
            <div class="kpi-card">
                <div class="kpi-label">ROI Total</div>
                <div class="kpi-value {roi_class}">{result.total_roi_pct:+.2f}%</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Winrate</div>
                <div class="kpi-value">{result.winrate:.1f}%</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Profit Factor</div>
                <div class="kpi-value">{result.profit_factor:.2f}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Max Drawdown</div>
                <div class="kpi-value negative">-{result.max_drawdown:.1f}%</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Ratio de Sharpe</div>
                <div class="kpi-value">{result.sharpe_ratio:.2f}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">CAGR</div>
                <div class="kpi-value">{result.cagr:+.2f}%</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Calmar Ratio</div>
                <div class="kpi-value">{result.calmar_ratio:.2f}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Expectancy</div>
                <div class="kpi-value">{result.expectancy:+.2f} $</div>
            </div>
        </div>

        <h2>📈 Graphiques de Performance</h2>
        <div style="background: white; border-radius: 8px; padding: 10px; margin-bottom: 30px;">
            {graph_html}
        </div>

        <div style="display: flex; gap: 20px; flex-wrap: wrap;">
            <div class="section" style="flex: 1; min-width: 300px;">
                <h2>⚙️ Paramètres Stratégie</h2>
                
                <h3 style="font-size: 16px; margin-top: 0;">📈 1. Filtres de Tendance</h3>
                <ul>
                    <li><strong>EMA Fast (Rapide) :</strong> {params.get('ema_fast', 'N/A')}</li>
                    <li><strong>EMA Slow (Lente) :</strong> {params.get('ema_slow', 'N/A')}</li>
                </ul>

                <h3 style="font-size: 16px; margin-top: 15px;">📊 2. Régime TREND (Avancé)</h3>
                <ul>
                    <li><strong>TREND ADX Min :</strong> {params.get('trend_adx_min', 'N/A')}</li>
                    <li><strong>Pente EMA Min :</strong> {params.get('trend_ema_slope_min', 'N/A')}</li>
                    <li><strong>Pullback Buffer :</strong> {params.get('trend_pullback_buffer', 'N/A')}</li>
                    <li><strong>Trend Score Min :</strong> {params.get('trend_min_score', 'N/A')}</li>
                    <li><strong>Trend SL Multiplier Factor :</strong> {params.get('trend_sl_factor', 'N/A')}</li>
                    <li><strong>Trend RR Factor :</strong> {params.get('trend_rr_factor', 'N/A')}</li>
                </ul>

                <h3 style="font-size: 16px; margin-top: 15px;">⚪ 3. Régime RANGE (Avancé)</h3>
                <ul>
                    <li><strong>RANGE ADX Max :</strong> {params.get('range_adx_max', 'N/A')}</li>
                    <li><strong>RSI Buy Level :</strong> {params.get('range_rsi_buy', 'N/A')}</li>
                    <li><strong>RSI Exit Level :</strong> {params.get('range_rsi_sell', 'N/A')}</li>
                    <li><strong>Min Rejection Size :</strong> {params.get('range_rejection_min', 'N/A')}</li>
                    <li><strong>Range Score Min :</strong> {params.get('range_min_score', 'N/A')}</li>
                    <li><strong>Range SL Multiplier Factor :</strong> {params.get('range_sl_factor', 'N/A')}</li>
                    <li><strong>Range RR Factor :</strong> {params.get('range_rr_factor', 'N/A')}</li>
                </ul>
            </div>

            <div class="section" style="flex: 1; min-width: 300px;">
                <h3 style="font-size: 16px; margin-top: 0;">⛔ 4. Zone NO_TRADE / Chaos</h3>
                <ul>
                    <li><strong>NoTrade ADX Low :</strong> {params.get('no_trade_adx_low', 'N/A')}</li>
                    <li><strong>NoTrade ADX High :</strong> {params.get('no_trade_adx_high', 'N/A')}</li>
                    <li><strong>Chaos ATR Max % :</strong> {params.get('chaos_atr_max', 'N/A')}%</li>
                </ul>

                <h3 style="font-size: 16px; margin-top: 15px;">📊 5. Filtres de Volatilité (ATR)</h3>
                <ul>
                    <li><strong>ATR Min % :</strong> {params.get('min_atr', 'N/A')}%</li>
                    <li><strong>ATR Max % :</strong> {params.get('max_atr', 'N/A')}%</li>
                </ul>

                <h3 style="font-size: 16px; margin-top: 15px;">🎯 6. Risk / Reward System</h3>
                <ul>
                    <li><strong>Risque/trade (%) :</strong> {params.get('risk_pct', 'N/A')}%</li>
                    <li><strong>SL basé sur ATR :</strong> {"Oui" if params.get('use_atr_sl') else "Non"}</li>
                    <li><strong>SL Multiplier :</strong> {params.get('sl_atr_mult', 'N/A')}</li>
                    <li><strong>TP basé sur RR :</strong> {"Oui" if params.get('use_rr') else "Non"}</li>
                    <li><strong>Reward Ratio (RR) :</strong> {params.get('rr_ratio', 'N/A')}</li>
                    <li><strong>SL Fixe (%) :</strong> {params.get('sl_pct', 'N/A')}%</li>
                    <li><strong>TP Fixe (%) :</strong> {params.get('tp_pct', 'N/A')}%</li>
                </ul>

                <h3 style="font-size: 16px; margin-top: 15px;">🧠 7. Protection & Cooldowns</h3>
                <ul>
                    <li><strong>Max Trend Losses :</strong> {params.get('max_trend_losses', 'N/A')}</li>
                    <li><strong>Max Range Losses :</strong> {params.get('max_range_losses', 'N/A')}</li>
                    <li><strong>Trend Cooldown (bars) :</strong> {params.get('trend_cooldown', 'N/A')}</li>
                    <li><strong>Range Cooldown (bars) :</strong> {params.get('range_cooldown', 'N/A')}</li>
                </ul>

                <h3 style="font-size: 16px; margin-top: 15px;">⏱️ 8. Filtres de Marché & Frais</h3>
                <ul>
                    <li><strong>Agressivité (Fréquence) :</strong> {params.get('agressivity', '20')}/100</li>
                    <li><strong>Uniquement Heures Fortes :</strong> {"Oui" if params.get('high_vol_only') else "Non"}</li>
                    <li><strong>Frais par trade (%) :</strong> {params.get('fee_pct', 'N/A')}%</li>
                    <li><strong>Slippage estimé (%) :</strong> {params.get('slippage_pct', 'N/A')}%</li>
                </ul>
            </div>
        </div>
        
        <div class="section">
            <h2>📊 Analyse par Régime</h2>
            <div style="display: flex; gap: 20px;">
                {reg_html}
            </div>
        </div>

        <div class="section">
            <h2>📉 Statistiques Trades</h2>
            <div style="display: flex; gap: 40px;">
                <ul>
                    <li><strong>Total Trades :</strong> {result.total_trades}</li>
                    <li><strong>Gagnants / Perdants :</strong> {result.winning_trades} / {result.losing_trades}</li>
                    <li><strong>Frais (estimés) :</strong> {result.total_fees:.2f} USDT</li>
                </ul>
                <ul>
                    <li><strong>Gain Moyen :</strong> +{result.avg_win:.2f} USDT</li>
                    <li><strong>Perte Moyenne :</strong> {result.avg_loss:.2f} USDT</li>
                    <li><strong>Pire Perte :</strong> {result.worst_trade:.2f} USDT</li>
                </ul>
            </div>
        </div>

        <div class="section">
            <h2>💡 Interprétation des Résultats</h2>
            <p>Cette section analyse mathématiquement la performance de votre stratégie sur la période donnée.</p>
            
            <h3>Profit Factor: {result.profit_factor:.2f} <span class="eval-badge bg-{pf_color}">{pf_eval}</span></h3>
            <p style="color: #94A3B8;">Le Profit Factor mesure la somme de vos gains divisée par la somme de vos pertes.</p>

            <h3>Max Drawdown: -{result.max_drawdown:.1f}% <span class="eval-badge bg-{dd_color}">{dd_eval}</span></h3>
            <p style="color: #94A3B8;">Le Drawdown mesure la plus grande chute de votre capital depuis son point le plus haut.</p>

            <h3>Ratio de Sharpe: {result.sharpe_ratio:.2f} <span class="eval-badge bg-{sr_color}">{sr_eval}</span></h3>
            <p style="color: #94A3B8;">Le Ratio de Sharpe pénalise les stratégies très volatiles.</p>
        </div>
    </body>
    """

    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Rapport Backtest</title>{style_css}</head>{html_body}</html>"

