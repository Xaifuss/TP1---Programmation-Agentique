# agentic/excel/__init__.py
"""
Module Excel d'AUSSI : lire, calculer et modifier des classeurs .xlsx à partir d'une demande.

    schemas.py      ce que le LLM envoie / reçoit (Pydantic)
    table.py        feuille -> tableau (en-tête, colonnes tolérantes, filtres typés, rendu markdown)
    expressions.py  évaluateur arithmétique sécurisé pour les colonnes calculées
    store.py        dossier de travail, chargement, sauvegarde atomique, undo, recalcul optionnel
    engine.py       ExcelEngine : l'API métier (indépendante du MCP)
    mcp_tools.py    enregistre les outils MCP (excel_*) sur le serveur existant
    samples.py      génère des classeurs d'exemple dans workspace/
"""
from .engine import ExcelEngine

__all__ = ["ExcelEngine"]
