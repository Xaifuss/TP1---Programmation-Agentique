# agentic/excel/table.py
# Vue "tableau" d'une feuille Excel : détection de l'en-tête, résolution tolérante des noms de
# colonnes, filtres typés, rendu markdown. Aucune écriture de fichier ici.
from __future__ import annotations

import difflib
import operator
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any, Iterable

from openpyxl.utils import get_column_letter

from .schemas import Filter

MAX_CELL_CHARS = 40


# Normalisation de texte

def fold(text: Any) -> str:
    """Minuscules, sans accents, espaces/underscores unifiés : 'Prix_Unitaire ' == 'prix unitaire'."""
    s = unicodedata.normalize("NFKD", str(text))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[\s_]+", " ", s).strip().casefold()


def is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_blank(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def to_number(x: Any) -> float | None:
    if is_num(x):
        return float(x)
    if isinstance(x, str):
        s = x.strip().replace("\u00a0", "").replace(" ", "").replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return None
    return None


def to_datetime(x: Any) -> datetime | None:
    if isinstance(x, datetime):
        return x
    if isinstance(x, date):
        return datetime.combine(x, time.min)
    if isinstance(x, str):
        s = x.strip()
        try:
            return datetime.fromisoformat(s)
        except ValueError:
            pass
        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                continue
    return None


def to_bool(x: Any) -> bool | None:
    if isinstance(x, bool):
        return x
    s = fold(x)
    if s in {"true", "vrai", "oui", "yes", "1"}:
        return True
    if s in {"false", "faux", "non", "no", "0"}:
        return False
    return None


def fmt_scalar(v: Any) -> str:
    """Valeur de cellule -> texte court et stable (pour markdown et messages)."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "vrai" if v else "faux"
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() and abs(v) < 1e15 else f"{v:.10g}"
    if isinstance(v, datetime):
        return v.date().isoformat() if v.time() == time.min else v.isoformat(sep=" ")
    if isinstance(v, date):
        return v.isoformat()
    return str(v)


# Comparaison typée pour les filtres

_OPS = {"==": operator.eq, "!=": operator.ne, ">": operator.gt, ">=": operator.ge,
        "<": operator.lt, "<=": operator.le}


def _bad_value(column: str, cell: Any, target: Any, kind: str) -> ValueError:
    return ValueError(f"Filtre sur '{column}' : la colonne contient des {kind} mais '{fmt_scalar(target)}' n'en est pas un.")


def matches(cell: Any, op: str, target: Any, column: str) -> bool:
    if op == "contains":
        return fold(fmt_scalar(target)) in fold(fmt_scalar(cell))

    if is_blank(cell):
        empty_target = is_blank(target)
        return empty_target if op == "==" else (not empty_target if op == "!=" else False)
    if target is None:
        return op == "!="

    cmp = _OPS[op]
    if isinstance(cell, bool):
        t = to_bool(target)
        if t is None or op not in ("==", "!="):
            raise _bad_value(column, cell, target, "booléens")
        return cmp(cell, t)

    if is_num(cell):
        t = to_number(target)
        if t is None:
            if op in ("==", "!="):
                return op == "!="
            raise _bad_value(column, cell, target, "nombres")
        return cmp(float(cell), t)

    if isinstance(cell, (datetime, date)):
        t = to_datetime(target)
        if t is None:
            if op in ("==", "!="):
                return op == "!="
            raise _bad_value(column, cell, target, "dates")
        c = to_datetime(cell)
        if t.time() == time.min:            # cible sans heure -> on compare les jours
            return cmp(c.date(), t.date())
        return cmp(c, t)

    # cellule texte
    if op not in ("==", "!="):
        na, nb = to_number(cell), to_number(target)
        if na is not None and nb is not None:
            return cmp(na, nb)
    return cmp(fold(cell), fold(fmt_scalar(target)))


# Tableau

@dataclass
class Row:
    number: int                       # numéro de ligne Excel
    values: dict[str, Any]


@dataclass
class Table:
    sheet: str
    ws_f: Any                         # feuille avec les formules
    ws_v: Any                         # feuille avec les valeurs en cache
    header_row: int
    col_start: int
    columns: list[str]
    rows: list[Row] = field(default_factory=list)
    stale_formulas: int = 0           # formules sans valeur en cache (jamais calculées par Excel)

    # colonnes

    def col_index(self, name: str) -> int:
        return self.col_start + self.columns.index(name)

    def resolve(self, name: str) -> str:
        """Nom approximatif -> nom exact, ou ValueError utile (suggestion + liste des colonnes)."""
        if name in self.columns:
            return name
        key = fold(name)
        found = [c for c in self.columns if fold(c) == key]
        if len(found) == 1:
            return found[0]
        if len(found) > 1:
            raise ValueError(f"Colonne '{name}' ambiguë entre {found}.")
        # pas de correspondance exacte : on propose les colonnes proches (similaires ou qui contiennent le mot)
        by_fold = {fold(c): c for c in self.columns}
        close = difflib.get_close_matches(key, list(by_fold), n=2, cutoff=0.6)
        close += [f for f in by_fold if f not in close and key and (key in f or f in key)]
        hint = ""
        if close:
            hint = " Voulais-tu dire " + " ou ".join(f"'{by_fold[f]}'" for f in close[:2]) + " ?"
        raise ValueError(f"Colonne '{name}' introuvable dans la feuille '{self.sheet}'.{hint} "
                         f"Colonnes disponibles : {self.columns}")

    def column_type(self, name: str) -> str:
        vals = [r.values[name] for r in self.rows if not is_blank(r.values[name])]
        if not vals:
            return "vide"
        kinds = {("booléen" if isinstance(v, bool) else "nombre" if is_num(v)
                  else "date" if isinstance(v, (datetime, date)) else "texte") for v in vals}
        return kinds.pop() if len(kinds) == 1 else "mixte"

    # lignes

    def select(self, where: Iterable[Filter | dict] | None = None, rows: list[int] | None = None) -> list[Row]:
        """Lignes qui satisfont TOUS les filtres (ET) et, si fourni, dont le numéro Excel est dans `rows`."""
        conds = []
        for f in where or []:
            f = Filter.model_validate(f)
            conds.append((self.resolve(f.column), f.op, f.value))

        selected = self.rows
        if rows is not None:
            by_number = {r.number: r for r in self.rows}
            unknown = [n for n in rows if n not in by_number]
            if unknown:
                first, last = (self.rows[0].number, self.rows[-1].number) if self.rows else (0, 0)
                raise ValueError(f"Ligne(s) {unknown} sans données. Les lignes de données vont de {first} à {last}.")
            selected = [by_number[n] for n in dict.fromkeys(rows)]

        return [r for r in selected if all(matches(r.values[c], op, v, c) for c, op, v in conds)]


def build_table(ws_f, ws_v) -> Table:
    """Repère l'en-tête (première ligne non vide) et charge les lignes de données."""
    header_row = header = None
    for idx, values in enumerate(ws_v.iter_rows(values_only=True), start=1):
        if any(not is_blank(v) for v in values):
            header_row, header = idx, list(values)
            break
    if header is None:
        raise ValueError(f"La feuille '{ws_v.title}' est vide.")

    filled = [i for i, v in enumerate(header) if not is_blank(v)]
    first, last = filled[0], filled[-1]
    names: list[str] = []
    for i in range(first, last + 1):
        name = str(header[i]).strip() if not is_blank(header[i]) else f"Colonne {get_column_letter(i + 1)}"
        base, n = name, 2
        while name in names:                      # doublons -> "Prix (2)"
            name, n = f"{base} ({n})", n + 1
        names.append(name)

    table = Table(sheet=ws_v.title, ws_f=ws_f, ws_v=ws_v, header_row=header_row,
                  col_start=first + 1, columns=names)

    kw = dict(min_row=header_row + 1, min_col=first + 1, max_col=last + 1, values_only=True)
    for number, (vals, forms) in enumerate(zip(ws_v.iter_rows(**kw), ws_f.iter_rows(**kw)), start=header_row + 1):
        if all(is_blank(v) for v in vals) and all(is_blank(f) for f in forms):
            continue
        for v, f in zip(vals, forms):
            if v is None and isinstance(f, str) and f.startswith("="):
                table.stale_formulas += 1
        table.rows.append(Row(number, dict(zip(names, vals))))
    return table


# Rendu markdown

def _cell_text(v: Any) -> str:
    s = fmt_scalar(v).replace("\n", " ").replace("|", "/")
    return s if len(s) <= MAX_CELL_CHARS else s[: MAX_CELL_CHARS - 1] + "…"


def render_md(columns: list[str], rows: list[Row]) -> str:
    """Tableau markdown. La colonne '#' donne le numéro de ligne Excel (utile pour cibler une ligne)."""
    if not rows:
        return "(aucune ligne)"
    lines = ["| # | " + " | ".join(columns) + " |", "|" + "---|" * (len(columns) + 1)]
    for r in rows:
        lines.append(f"| {r.number} | " + " | ".join(_cell_text(r.values.get(c)) for c in columns) + " |")
    return "\n".join(lines)
