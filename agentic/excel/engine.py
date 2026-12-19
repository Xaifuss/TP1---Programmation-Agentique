# agentic/excel/engine.py
#
# Moteur Excel indépendant du MCP et du LLM (comme agentic/engine.py pour les jeux).
#
# Responsabilités :
#   - décrire un classeur (feuilles, colonnes, types)
#   - lire / filtrer / trier des lignes
#   - calculer (somme, moyenne, ...) avec Python, jamais avec le LLM
#   - modifier un tableau (mettre à jour, ajouter des lignes, ajouter une colonne) + annuler
#
# Toutes les erreurs de l'utilisateur / du LLM sont des ValueError avec un message qui dit
# comment corriger (colonnes disponibles, fichier proche, ...). MCP les renvoie tel quel au LLM
# qui peut alors se corriger ou poser une question à l'utilisateur.
from __future__ import annotations

import logging
import statistics
import threading
from copy import copy
from datetime import date, datetime
from typing import Any

from . import store
from .expressions import clean_number, compile_expression
from .schemas import (CellValue, ComputeResult, EditResult, Filter, GroupValue, Operation,
                      SheetInfo, TableView, WorkbookView)
from .table import (Row, Table, build_table, fmt_scalar, fold, is_blank, is_num, render_md,
                    to_datetime, to_number)

logger = logging.getLogger("aussi.excel")

DEFAULT_LIMIT = 15
MAX_LIMIT = 50
MAX_GROUPS = 30
MAX_APPEND = 100
PREVIEW_ROWS = 5

# Une seule écriture à la fois (le serveur MCP peut recevoir des appels concurrents).
_WRITE_LOCK = threading.RLock()


class ExcelEngine:
    """API principale du module Excel."""

    # Aides internes

    @staticmethod
    def _open(file: str | None, sheet: str | None):
        """Retourne (chemin, classeur formules, tableau de la feuille demandée)."""
        path = store.resolve_path(file)
        wb_f, wb_v = store.load(path)
        names = wb_v.sheetnames
        if sheet is None or not sheet.strip():
            if len(names) != 1:
                raise ValueError(f"'{path.name}' contient plusieurs feuilles : {names}. Précise 'sheet'.")
            name = names[0]
        else:
            matches = [n for n in names if n == sheet] or [n for n in names if fold(n) == fold(sheet)]
            if not matches:
                raise ValueError(f"Feuille '{sheet}' introuvable dans '{path.name}'. Feuilles : {names}")
            name = matches[0]
        return path, wb_f, build_table(wb_f[name], wb_v[name])

    @staticmethod
    def _commit(wb_f, path) -> str:
        """Sauvegarde et retourne une éventuelle remarque sur les formules."""
        store.save(wb_f, path)
        if not store.has_formulas(wb_f):
            return ""
        if store.recalc_enabled() and store.recalculate(path):
            return " Formules recalculées."
        return (" Le classeur contient des formules : leurs valeurs seront recalculées à la prochaine "
                "ouverture dans Excel (d'ici là, elles apparaissent vides pour excel_read/excel_compute).")

    @staticmethod
    def _stale_note(table: Table) -> str:
        if not table.stale_formulas:
            return ""
        return (f" Attention : {table.stale_formulas} cellule(s) de formule n'ont pas de valeur calculée "
                "(ouvre et enregistre le fichier dans Excel) : elles sont comptées comme vides.")

    @staticmethod
    def _coerce(table: Table, column: str, value: CellValue) -> CellValue:
        """'12' -> 12 si la colonne est numérique ; '2026-01-05' -> date si la colonne contient des dates."""
        if not isinstance(value, str) or value.startswith("="):
            return value
        kind = table.column_type(column)
        if kind == "nombre" and (n := to_number(value)) is not None:
            return int(n) if n.is_integer() else n
        if kind == "date" and (d := to_datetime(value)) is not None:
            return d
        return value

    # Lecture

    @classmethod
    def describe(cls, file: str | None = None) -> WorkbookView:
        files = store.list_files()
        if file is None or not file.strip():
            msg = (f"{len(files)} fichier(s) Excel disponible(s)." if files
                   else f"Aucun fichier .xlsx dans {store.workspace()}. Dépose-y un classeur.")
            return WorkbookView(files_available=files, message=msg)

        path = store.resolve_path(file)
        _, wb_v = store.load(path)
        sheets = []
        for ws in wb_v.worksheets:
            try:
                t = build_table(ws, ws)
            except ValueError:
                sheets.append(SheetInfo(name=ws.title, rows=0, columns={}, sample="(feuille vide)"))
                continue
            sheets.append(SheetInfo(
                name=ws.title, rows=len(t.rows),
                columns={c: t.column_type(c) for c in t.columns},
                sample=render_md(t.columns, t.rows[:3]),
            ))
        return WorkbookView(files_available=files, file=path.name, sheets=sheets,
                            message=f"{len(sheets)} feuille(s).")

    @classmethod
    def read_rows(cls, file: str, sheet: str | None = None, columns: list[str] | None = None,
                  where: list[Filter] | None = None, sort_by: str | None = None, descending: bool = False,
                  limit: int = DEFAULT_LIMIT, offset: int = 0) -> TableView:
        path, _, table = cls._open(file, sheet)
        limit = max(1, min(limit, MAX_LIMIT))
        offset = max(0, offset)
        cols = [table.resolve(c) for c in columns] if columns else table.columns

        rows = table.select(where)
        if sort_by:
            rows = cls._sort(rows, table.resolve(sort_by), descending)
        page = rows[offset: offset + limit]
        truncated = offset + len(page) < len(rows)

        msg = f"{len(page)} ligne(s) affichée(s) sur {len(rows)}."
        if truncated:
            msg += f" Il en reste {len(rows) - offset - len(page)} : utilise offset={offset + len(page)} pour la suite."
        msg += cls._stale_note(table)
        return TableView(file=path.name, sheet=table.sheet, total_matching=len(rows), returned=len(page),
                         truncated=truncated, table=render_md(cols, page), message=msg)

    @staticmethod
    def _sort(rows: list[Row], column: str, descending: bool) -> list[Row]:
        def key(r: Row):
            v = r.values[column]
            if is_num(v):
                return (0, float(v))
            if isinstance(v, (datetime, date)):
                return (1, to_datetime(v).timestamp())
            return (2, fold(v))

        filled = [r for r in rows if not is_blank(r.values[column])]
        empty = [r for r in rows if is_blank(r.values[column])]
        try:
            filled.sort(key=key, reverse=descending)
        except TypeError:
            raise ValueError(f"Tri impossible sur '{column}' : types de valeurs incompatibles.") from None
        return filled + empty                                  # les cellules vides restent à la fin

    # Calcul

    @classmethod
    def compute(cls, file: str, operation: Operation, sheet: str | None = None, column: str | None = None,
                where: list[Filter] | None = None, group_by: str | None = None) -> ComputeResult:
        path, _, table = cls._open(file, sheet)
        col = table.resolve(column) if column else None
        if col is None and operation != "count":
            raise ValueError(f"L'opération '{operation}' demande une colonne ('column'). "
                             f"Colonnes disponibles : {table.columns}")
        rows = table.select(where)
        label = cls._describe_op(operation, col)
        scope = f" ({len(rows)} ligne(s)" + (", filtrées" if where else "") + ")"
        note = cls._stale_note(table)

        if group_by:
            gcol = table.resolve(group_by)
            buckets: dict[str, list[Row]] = {}
            for r in rows:
                buckets.setdefault(fmt_scalar(r.values[gcol]) or "(vide)", []).append(r)
            groups = []
            for g, rs in list(buckets.items())[:MAX_GROUPS]:
                groups.append(GroupValue(group=g, value=cls._aggregate(operation, col, rs)[0], rows=len(rs)))
            extra = f" {len(buckets) - MAX_GROUPS} groupe(s) non affiché(s)." if len(buckets) > MAX_GROUPS else ""
            lines = "; ".join(f"{g.group} = {fmt_scalar(g.value)}" for g in groups)
            return ComputeResult(file=path.name, sheet=table.sheet, operation=operation, column=col,
                                 value=None, groups=groups, rows_used=len(rows),
                                 message=f"{label} par '{gcol}'{scope} : {lines}.{extra}{note}")

        value, ignored = cls._aggregate(operation, col, rows)
        msg = f"{label}{scope} = {fmt_scalar(value)}."
        if ignored:
            msg += f" {ignored} cellule(s) non numérique(s) ignorée(s)."
        return ComputeResult(file=path.name, sheet=table.sheet, operation=operation, column=col, value=value,
                             rows_used=len(rows), message=msg + note)

    @staticmethod
    def _describe_op(op: str, col: str | None) -> str:
        names = {"sum": "Somme", "mean": "Moyenne", "min": "Minimum", "max": "Maximum", "count": "Nombre",
                 "median": "Médiane", "count_distinct": "Nombre de valeurs distinctes"}
        return f"{names[op]} de '{col}'" if col else f"{names[op]} de lignes"

    @staticmethod
    def _aggregate(op: str, col: str | None, rows: list[Row]) -> tuple[Any, int]:
        """(valeur, nombre de cellules non numériques ignorées)."""
        if col is None:                                        # count sans colonne = nombre de lignes
            return len(rows), 0
        values = [r.values[col] for r in rows if not is_blank(r.values[col])]
        if op == "count":
            return len(values), 0
        if op == "count_distinct":
            return len({fold(v) if isinstance(v, str) else v for v in values}), 0

        if op in ("sum", "mean", "median"):
            nums = [v for v in values if is_num(v)]
            ignored = len(values) - len(nums)
            if values and not nums:
                raise ValueError(f"La colonne '{col}' ne contient pas de nombres : impossible de calculer '{op}'.")
            if not nums:
                return (0 if op == "sum" else None), 0
            res = {"sum": sum, "mean": statistics.fmean, "median": statistics.median}[op](nums)
            return clean_number(res), ignored

        # min / max : nombres ou dates
        if not values:
            return None, 0
        try:
            res = (min if op == "min" else max)(values)
        except TypeError:
            raise ValueError(f"'{op}' impossible sur '{col}' : la colonne mélange plusieurs types de valeurs.") from None
        return (clean_number(res) if is_num(res) else fmt_scalar(res)), 0

    # Modification

    @classmethod
    def update_rows(cls, file: str, set_values: dict[str, CellValue], sheet: str | None = None,
                    where: list[Filter] | None = None, rows: list[int] | None = None) -> EditResult:
        if not set_values:
            raise ValueError("Précise 'set_values' : les colonnes à modifier et leur nouvelle valeur.")
        if not where and not rows:
            raise ValueError("Précise quelles lignes modifier : 'where' (filtres) ou 'rows' (numéros de ligne Excel). "
                             "Pour modifier TOUTES les lignes, utilise excel_add_column.")
        with _WRITE_LOCK:
            path, wb_f, table = cls._open(file, sheet)
            updates = {table.resolve(c): v for c, v in set_values.items()}
            targets = table.select(where, rows)
            if not targets:
                return EditResult(file=path.name, sheet=table.sheet, action="update", rows_affected=0,
                                  message="Aucune ligne ne correspond : rien n'a été modifié.", can_undo=False)
            ws = table.ws_f
            for r in targets:
                for col, v in updates.items():
                    new = cls._coerce(table, col, v)
                    ws.cell(row=r.number, column=table.col_index(col)).value = new
                    r.values[col] = new
            note = cls._commit(wb_f, path)
            logger.info("update_rows file=%s sheet=%s rows=%d", path.name, table.sheet, len(targets))
            return EditResult(
                file=path.name, sheet=table.sheet, action="update", rows_affected=len(targets),
                preview=render_md(list(updates), targets[:PREVIEW_ROWS]),
                message=f"{len(targets)} ligne(s) modifiée(s) dans '{table.sheet}'." + note)

    @classmethod
    def append_rows(cls, file: str, rows: list[dict[str, CellValue]], sheet: str | None = None) -> EditResult:
        if not rows:
            raise ValueError("Précise 'rows' : une liste de lignes, chacune de la forme {colonne: valeur}.")
        if len(rows) > MAX_APPEND:
            raise ValueError(f"Maximum {MAX_APPEND} lignes par appel.")
        with _WRITE_LOCK:
            path, wb_f, table = cls._open(file, sheet)
            resolved = [{table.resolve(c): v for c, v in row.items()} for row in rows]
            ws = table.ws_f
            last = table.rows[-1].number if table.rows else table.header_row
            added: list[Row] = []
            for offset, values in enumerate(resolved, start=1):
                number = last + offset
                for col in table.columns:
                    cell = ws.cell(row=number, column=table.col_index(col))
                    if col in values:
                        cell.value = cls._coerce(table, col, values[col])
                    if last > table.header_row:                       # même mise en forme que la dernière ligne
                        cell._style = copy(ws.cell(row=last, column=table.col_index(col))._style)
                added.append(Row(number, {c: values.get(c) for c in table.columns}))
            note = cls._commit(wb_f, path)
            logger.info("append_rows file=%s sheet=%s rows=%d", path.name, table.sheet, len(added))
            return EditResult(
                file=path.name, sheet=table.sheet, action="append", rows_affected=len(added),
                preview=render_md(table.columns, added[:PREVIEW_ROWS]),
                message=f"{len(added)} ligne(s) ajoutée(s) à '{table.sheet}' (lignes {added[0].number} à {added[-1].number})."
                        + note)

    @classmethod
    def add_column(cls, file: str, name: str, sheet: str | None = None, expression: str | None = None,
                   value: CellValue = None) -> EditResult:
        """Ajoute une colonne à droite : calculée ([Prix] * [Quantité]) ou constante."""
        name = (name or "").strip()
        if not name:
            raise ValueError("Précise le nom de la nouvelle colonne ('name').")
        if (expression is None) == (value is None):
            raise ValueError("Fournis soit 'expression' (ex. [Prix] * [Quantité]), soit 'value' (valeur constante).")
        with _WRITE_LOCK:
            path, wb_f, table = cls._open(file, sheet)
            if any(fold(c) == fold(name) for c in table.columns):
                raise ValueError(f"La colonne '{name}' existe déjà. Choisis un autre nom, "
                                 "ou utilise excel_update pour modifier ses valeurs.")
            fn = compile_expression(expression, table)[0] if expression is not None else None

            ws, col_idx = table.ws_f, table.col_start + len(table.columns)
            head = ws.cell(row=table.header_row, column=col_idx)
            head.value = name
            prev_head = ws.cell(row=table.header_row, column=col_idx - 1)
            head._style = copy(prev_head._style)
            ws.column_dimensions[head.column_letter].width = max(12, len(name) + 2)

            empty = 0
            for r in table.rows:
                v = fn(r.values) if fn else value
                if v is None:
                    empty += 1
                ws.cell(row=r.number, column=col_idx).value = v
                r.values[name] = v
            table.columns.append(name)
            note = cls._commit(wb_f, path)
            logger.info("add_column file=%s sheet=%s name=%s", path.name, table.sheet, name)

            msg = f"Colonne '{name}' ajoutée à '{table.sheet}' ({len(table.rows) - empty} valeur(s))."
            if empty:
                msg += f" {empty} ligne(s) laissée(s) vide(s) (valeur manquante ou division par zéro)."
            return EditResult(file=path.name, sheet=table.sheet, action="add_column", rows_affected=len(table.rows),
                              preview=render_md([name], table.rows[:PREVIEW_ROWS]), message=msg + note)

    @classmethod
    def undo_last_change(cls, file: str) -> EditResult:
        with _WRITE_LOCK:
            path = store.resolve_path(file)
            when = store.restore_last(path)
            if when is None:
                raise ValueError(f"Aucune modification à annuler pour '{path.name}'.")
            remaining = len(store.backups_of(path))
            logger.info("undo file=%s", path.name)
            return EditResult(file=path.name, action="undo", rows_affected=0, can_undo=remaining > 0,
                              message=f"Dernière modification annulée : '{path.name}' est revenu à son état du {when}. "
                                      f"{remaining} annulation(s) encore possible(s).")
