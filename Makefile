# ============================================================
# SUIBot Makefile - Commandes de développement
# Utilise UV pour la gestion des dépendances
# ============================================================

.PHONY: install demo real test lint format clean help

# ─── Variables ────────────────────────────────────────────────────
PYTHON := uv run python
STREAMLIT := uv run streamlit

# ─── Aide ─────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "  🤖 SUIBot - Commandes disponibles"
	@echo ""
	@echo "  make install    → Installe toutes les dépendances avec UV"
	@echo "  make demo       → Lance l'interface en mode PAPER (simulation)"
	@echo "  make real       → Lance l'interface en mode REAL (⚠️ argent réel)"
	@echo "  make test       → Exécute les tests unitaires"
	@echo "  make lint       → Vérifie la qualité du code"
	@echo "  make format     → Formate le code automatiquement"
	@echo "  make clean      → Supprime les fichiers temporaires"
	@echo ""

# ─── Installation ─────────────────────────────────────────────────
install:
	@echo "📦 Installation des dépendances avec UV..."
	@if not exist .env (copy .env.example .env && echo ✅ Fichier .env créé depuis .env.example)
	uv sync
	@echo ""
	@echo "✅ Installation terminée !"
	@echo ""
	@echo "Prochaines étapes :"
	@echo "  1. Ouvrir .env et vérifier les paramètres"
	@echo "  2. Lancer : make demo"
	@echo ""

# ─── Lancement Paper Trading ──────────────────────────────────────
demo:
	@echo "🚀 Lancement SUIBot en mode PAPER (simulation)..."
	@echo "📄 Aucun argent réel ne sera utilisé"
	@echo ""
	$(STREAMLIT) run app/main.py --server.port=8501 --server.headless=false

# ─── Lancement mode réel ──────────────────────────────────────────
real:
	@echo ""
	@echo "⚠️  ═══════════════════════════════════════════"
	@echo "⚠️  ATTENTION : MODE TRADING RÉEL"
	@echo "⚠️  Des ordres RÉELS seront exécutés !"
	@echo "⚠️  Assurez-vous d'avoir configuré .env"
	@echo "⚠️  ═══════════════════════════════════════════"
	@echo ""
	set TRADING_MODE=REAL && $(STREAMLIT) run app/main.py --server.port=8501

# ─── Tests ────────────────────────────────────────────────────────
test:
	@echo "🧪 Exécution des tests..."
	uv run pytest tests/ -v --tb=short

test-cov:
	@echo "🧪 Tests avec couverture..."
	uv run pytest tests/ -v --cov=app --cov-report=term-missing --cov-report=html

# ─── Qualité code ─────────────────────────────────────────────────
lint:
	@echo "🔍 Vérification qualité du code..."
	uv run ruff check app/ tests/

format:
	@echo "✨ Formatage du code..."
	uv run ruff format app/ tests/
	uv run ruff check --fix app/ tests/

# ─── Nettoyage ────────────────────────────────────────────────────
clean:
	@echo "🧹 Nettoyage..."
	if exist .ruff_cache rmdir /s /q .ruff_cache
	if exist .pytest_cache rmdir /s /q .pytest_cache
	if exist htmlcov rmdir /s /q htmlcov
	for /r %%d in (__pycache__) do @if exist "%%d" rmdir /s /q "%%d"
	@echo "✅ Nettoyage terminé"

reset-paper:
	@echo "🔄 Réinitialisation du paper trading..."
	$(PYTHON) -c "from app.data.database import Database; db = Database(); db.reset_paper_data(); print('✅ Paper trading réinitialisé')"
