# agentic/excel/schemas.py
# Ce que le LLM REÇOIT et ENVOIE pour les outils Excel (même rôle que agentic/schemas.py pour les jeux).
#
# Principe de conception : le LLM ne calcule jamais et ne recopie jamais de tableau.
#   - il désigne un fichier / une feuille / des colonnes par leur NOM ;
#   - Python lit, filtre, calcule et écrit ;
#   - le LLM reçoit un résultat compact (tableau markdown + message déjà formulé).
from typing import Literal

from pydantic import BaseModel, Field

# Valeur d'une cellule telle que le LLM peut l'écrire dans un appel d'outil.
type CellValue = str | int | float | bool | None

type FilterOp = Literal["==", "!=", ">", ">=", "<", "<=", "contains"]
type Operation = Literal["sum", "mean", "min", "max", "count", "median", "count_distinct"]


class Filter(BaseModel):
    """Condition sur une colonne (plusieurs = ET)."""

    column: str
    op: FilterOp = "=="
    value: CellValue = Field(description="Dates : AAAA-MM-JJ")


# Sorties


class SheetInfo(BaseModel):
    name: str
    rows: int = Field(description="Nombre de lignes de données (en-tête exclu)")
    columns: dict[str, str] = Field(description="nom de colonne -> type (nombre, texte, date, booléen, mixte, vide)")
    sample: str = Field(description="Premières lignes, en tableau markdown (la colonne # = numéro de ligne Excel)")


class WorkbookView(BaseModel):
    """Réponse de excel_describe : soit la liste des fichiers, soit le détail d'un classeur."""

    files_available: list[str]
    file: str | None = None
    sheets: list[SheetInfo] = []
    message: str | None = None


class TableView(BaseModel):
    """Réponse de excel_read."""

    file: str
    sheet: str
    total_matching: int = Field(description="Nombre total de lignes qui correspondent aux filtres")
    returned: int
    truncated: bool
    table: str = Field(description="Tableau markdown. La colonne # est le numéro de ligne Excel.")
    message: str | None = None


class GroupValue(BaseModel):
    group: str
    value: float | int | str | None
    rows: int


class ComputeResult(BaseModel):
    """Réponse de excel_compute. La valeur est calculée par Python, jamais par le LLM."""

    file: str
    sheet: str
    operation: str
    column: str | None
    value: float | int | str | None = Field(description="Résultat global (absent si group_by)")
    groups: list[GroupValue] | None = None
    rows_used: int
    message: str


class EditResult(BaseModel):
    """Réponse des outils qui modifient un fichier."""

    file: str
    sheet: str | None = None
    action: str
    rows_affected: int
    preview: str | None = Field(default=None, description="Lignes touchées après modification (markdown)")
    message: str
    can_undo: bool = True
