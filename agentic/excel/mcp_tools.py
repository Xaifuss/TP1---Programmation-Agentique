# agentic/excel/mcp_tools.py
#
# Expose ExcelEngine comme outils MCP. Même rôle que les outils de jeu dans agentic/mcp_server.py :
# ce fichier ne fait que le lien MCP <-> moteur.
#
# Les descriptions sont VOLONTAIREMENT courtes : le contexte du modèle local (qwen3:8b, num_ctx limité)
# est partagé avec les outils de jeu, et chaque mot de description est relu à chaque tour.
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from agentic.excel.engine import ExcelEngine
from agentic.excel.schemas import (CellValue, ComputeResult, EditResult, Filter, Operation,
                                   TableView, WorkbookView)

FILE = Annotated[str, Field(description="Nom du fichier .xlsx")]
SHEET = Annotated[str | None, Field(description="Feuille (inutile s'il n'y en a qu'une)")]
WHERE = Annotated[list[Filter] | None, Field(description="Filtres (ET)")]


def register_excel_tools(mcp: FastMCP) -> None:

    @mcp.tool()
    def excel_describe(
        file: Annotated[str | None, Field(description="Fichier ; vide = liste des fichiers")] = None,
    ) -> WorkbookView:
        """Sans fichier : liste les classeurs. Avec fichier : feuilles, colonnes (types) et aperçu. À appeler AVANT toute lecture/modification."""
        return ExcelEngine.describe(file)

    @mcp.tool()
    def excel_read(
        file: FILE,
        sheet: SHEET = None,
        columns: Annotated[list[str] | None, Field(description="Colonnes à afficher (toutes par défaut)")] = None,
        where: WHERE = None,
        sort_by: Annotated[str | None, Field(description="Colonne de tri")] = None,
        descending: bool = False,
        limit: Annotated[int, Field(description="Max 50", ge=1)] = 15,
        offset: Annotated[int, Field(description="Pagination", ge=0)] = 0,
    ) -> TableView:
        """Lit des lignes (filtres, tri). La colonne # = numéro de ligne Excel."""
        return ExcelEngine.read_rows(file, sheet, columns, where, sort_by, descending, limit, offset)

    @mcp.tool()
    def excel_compute(
        file: FILE,
        operation: Annotated[Operation, Field(description="sum, mean, min, max, count, median, count_distinct")],
        column: Annotated[str | None, Field(description="Colonne (inutile pour count)")] = None,
        sheet: SHEET = None,
        where: WHERE = None,
        group_by: Annotated[str | None, Field(description="Un résultat par valeur de cette colonne")] = None,
    ) -> ComputeResult:
        """Somme, moyenne, min, max... avec filtres/regroupement. Ne calcule JAMAIS toi-même."""
        return ExcelEngine.compute(file, operation, sheet, column, where, group_by)

    @mcp.tool()
    def excel_update(
        file: FILE,
        set_values: Annotated[dict[str, CellValue], Field(description="{colonne: nouvelle valeur}")],
        sheet: SHEET = None,
        where: WHERE = None,
        rows: Annotated[list[int] | None, Field(description="Numéros de ligne Excel (colonne #)")] = None,
    ) -> EditResult:
        """Modifie des cellules des lignes choisies par where et/ou rows (obligatoire). Annulable."""
        return ExcelEngine.update_rows(file, set_values, sheet, where, rows)

    @mcp.tool()
    def excel_append(
        file: FILE,
        rows: Annotated[list[dict[str, CellValue]], Field(description="[{colonne: valeur}, ...]")],
        sheet: SHEET = None,
    ) -> EditResult:
        """Ajoute des lignes à la fin du tableau. Les colonnes non précisées restent vides."""
        return ExcelEngine.append_rows(file, rows, sheet)

    @mcp.tool()
    def excel_add_column(
        file: FILE,
        name: Annotated[str, Field(description="Nom de la nouvelle colonne")],
        expression: Annotated[str | None, Field(description="Ex. [Prix] * [Quantité] * 1.15")] = None,
        value: Annotated[CellValue, Field(description="Constante (au lieu de expression)")] = None,
        sheet: SHEET = None,
    ) -> EditResult:
        """Ajoute une colonne calculée (expression) ou constante (value)."""
        return ExcelEngine.add_column(file, name, sheet, expression, value)

    @mcp.tool()
    def excel_undo(file: FILE) -> EditResult:
        """Annule la dernière modification faite à ce fichier."""
        return ExcelEngine.undo_last_change(file)
