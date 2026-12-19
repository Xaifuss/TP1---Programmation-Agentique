# agentic/excel/samples.py
# Génère des classeurs d'exemple pour tester le module et préparer la démonstration.
#
#     python -m agentic.excel.samples          -> crée workspace/ventes.xlsx et workspace/etudiants.xlsx
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from . import store

_HEAD_FILL = PatternFill("solid", fgColor="DDEBF7")


def _style_header(ws) -> None:
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = _HEAD_FILL
        cell.alignment = Alignment(horizontal="center")
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = max(12, max(len(str(c.value or "")) for c in col) + 2)


def make_ventes(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Ventes"
    ws.append(["Date", "Produit", "Catégorie", "Quantité", "Prix unitaire", "Région"])
    data = [
        ("2026-01-05", "Clavier", "Informatique", 12, 49.9, "Saguenay"),
        ("2026-01-09", "Souris", "Informatique", 30, 19.5, "Québec"),
        ("2026-01-14", "Écran 24\"", "Informatique", 6, 189.0, "Montréal"),
        ("2026-01-21", "Chaise", "Mobilier", 4, 129.0, "Saguenay"),
        ("2026-02-02", "Bureau", "Mobilier", 3, 349.0, "Québec"),
        ("2026-02-11", "Lampe", "Mobilier", 15, 34.9, "Montréal"),
        ("2026-02-18", "Clavier", "Informatique", 8, 49.9, "Montréal"),
        ("2026-02-25", "Écran 24\"", "Informatique", 5, 189.0, "Saguenay"),
        ("2026-03-03", "Souris", "Informatique", 22, 19.5, "Saguenay"),
        ("2026-03-12", "Chaise", "Mobilier", 7, 129.0, "Québec"),
        ("2026-03-19", "Casque", "Audio", 10, 79.0, "Montréal"),
        ("2026-03-27", "Casque", "Audio", 6, 79.0, "Saguenay"),
        ("2026-04-06", "Haut-parleur", "Audio", 9, 59.0, "Québec"),
        ("2026-04-15", "Bureau", "Mobilier", 2, 349.0, "Saguenay"),
        ("2026-04-22", "Clavier", "Informatique", 14, 49.9, "Québec"),
        ("2026-05-04", "Lampe", "Mobilier", 11, 34.9, "Saguenay"),
        ("2026-05-13", "Haut-parleur", "Audio", 5, 59.0, "Montréal"),
        ("2026-05-20", "Souris", "Informatique", 18, 19.5, "Montréal"),
    ]
    for d, *rest in data:
        ws.append([datetime.fromisoformat(d), *rest])
    for row in ws.iter_rows(min_row=2):
        row[0].number_format = "yyyy-mm-dd"
        row[4].number_format = '#,##0.00 "$"'
    _style_header(ws)

    obj = wb.create_sheet("Objectifs")
    obj.append(["Région", "Objectif mensuel"])
    for r, v in (("Saguenay", 2500), ("Québec", 3000), ("Montréal", 4000)):
        obj.append([r, v])
    _style_header(obj)
    wb.save(path)


def make_etudiants(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Notes"
    ws.append(["Nom", "Groupe", "Note TP1", "Note TP2", "Note TP3"])
    rows = [("Alice Martin", "A", 82, 90, 88), ("Bruno Tremblay", "A", 65, 70, None),
            ("Chloé Gagnon", "B", 91, 85, 94), ("David Roy", "B", 58, 62, 71),
            ("Emma Lavoie", "A", 77, 80, 83), ("Félix Bouchard", "B", 49, 55, 60)]
    for r in rows:
        ws.append(list(r))
    _style_header(ws)
    wb.save(path)


def make_all(directory: Path | None = None) -> list[Path]:
    directory = directory or store.workspace()
    directory.mkdir(parents=True, exist_ok=True)
    made = []
    for name, fn in (("ventes.xlsx", make_ventes), ("etudiants.xlsx", make_etudiants)):
        fn(directory / name)
        made.append(directory / name)
    return made


if __name__ == "__main__":
    for p in make_all():
        print("créé :", p)
