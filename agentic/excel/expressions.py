# agentic/excel/expressions.py
# Évaluateur arithmétique SÉCURISÉ pour les colonnes calculées, ex. "[Prix unitaire] * [Quantité] * 1.15".
#
# On n'utilise JAMAIS eval() : l'expression est analysée avec `ast` et seuls quelques noeuds sont
# acceptés (nombres, + - * / // %, parenthèses, round/abs/min/max). Un texte venu du LLM ne peut
# donc pas exécuter de code.
from __future__ import annotations

import ast
import operator
import re
from typing import Any, Callable

from .table import Table, to_number

_BRACKET = re.compile(r"\[([^\[\]]+)\]")
_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {"round": round, "abs": abs, "min": min, "max": max}
MAX_LEN = 200


class _Missing(Exception):
    """Une colonne utilisée est vide ou non numérique sur cette ligne -> résultat vide."""


def _check(node: ast.AST) -> None:
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        _check(node.left), _check(node.right)
    elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        _check(node.operand)
    elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        pass
    elif isinstance(node, ast.Name):
        if not re.fullmatch(r"c\d+", node.id):
            raise ValueError(f"Nom '{node.id}' non autorisé : les colonnes s'écrivent entre crochets, ex. [Prix].")
    elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS
          and not node.keywords):
        for a in node.args:
            _check(a)
    else:
        raise ValueError("Expression non autorisée. Utilise des nombres, des colonnes [Nom], + - * / // %, "
                         "des parenthèses et round/abs/min/max.")


def _eval(node: ast.AST, env: dict[str, Any]) -> float:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        n = to_number(env[node.id])
        if n is None:
            raise _Missing
        return n
    if isinstance(node, ast.UnaryOp):
        return _UNARY[type(node.op)](_eval(node.operand, env))
    if isinstance(node, ast.BinOp):
        return _BIN[type(node.op)](_eval(node.left, env), _eval(node.right, env))
    if isinstance(node, ast.Call):
        return _FUNCS[node.func.id](*[_eval(a, env) for a in node.args])
    raise ValueError("Expression non autorisée.")


def clean_number(v: float) -> float | int:
    """2.0 -> 2 ; 0.30000000000000004 -> 0.3"""
    if isinstance(v, float):
        return int(v) if v.is_integer() and abs(v) < 1e15 else round(v, 10)
    return v


def compile_expression(expr: str, table: Table) -> tuple[Callable[[dict[str, Any]], float | int | None], list[str]]:
    """Retourne (fonction ligne -> nombre|None, colonnes utilisées)."""
    if len(expr) > MAX_LEN:
        raise ValueError(f"Expression trop longue (max {MAX_LEN} caractères).")
    if "[" not in expr:
        raise ValueError("Écris les colonnes entre crochets, ex. [Prix unitaire] * [Quantité].")

    used: list[str] = []

    def repl(m: re.Match) -> str:
        col = table.resolve(m.group(1).strip())
        if col not in used:
            used.append(col)
        return f"c{used.index(col)}"

    try:
        tree = ast.parse(_BRACKET.sub(repl, expr).strip(), mode="eval")
    except SyntaxError:
        raise ValueError(f"Expression invalide : {expr!r}. Exemple : [Prix unitaire] * [Quantité] * 1.15") from None
    _check(tree.body)

    def fn(values: dict[str, Any]) -> float | int | None:
        env = {f"c{i}": values.get(col) for i, col in enumerate(used)}
        try:
            return clean_number(_eval(tree.body, env))
        except (_Missing, ZeroDivisionError, OverflowError):
            return None

    return fn, used
