# agentic/excel/store.py
# Accès disque : dossier de travail "bac à sable", chargement, sauvegarde atomique, sauvegardes
# de sécurité (undo) et recalcul optionnel des formules via LibreOffice.
#
# Règles de sécurité :
#   - le LLM ne manipule que des NOMS de fichiers : tout est résolu dans le dossier de travail
#     (workspace/ par défaut, ou la variable d'environnement AUSSI_EXCEL_DIR) ;
#   - seuls les .xlsx sont acceptés ;
#   - AVANT chaque écriture, une copie est placée dans workspace/.backups/ (voir restore_last).
from __future__ import annotations

import difflib
import os
import re
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path, PureWindowsPath

from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .table import fold

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "workspace"     # <racine du projet>/workspace
KEEP_BACKUPS = 10


def workspace() -> Path:
    path = Path(os.environ.get("AUSSI_EXCEL_DIR") or DEFAULT_DIR).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_files() -> list[str]:
    return sorted(p.name for p in workspace().glob("*.xlsx") if not p.name.startswith(("~$", ".")))


def resolve_path(file: str | None) -> Path:
    """Nom donné par le LLM -> chemin réel DANS le dossier de travail (tolère casse, accents, .xlsx absent)."""
    files = list_files()
    name = PureWindowsPath((file or "").strip()).name         # supprime tout dossier ("../", "C:\\...")
    if name in {"", ".", ".."}:
        raise ValueError(f"Précise le nom du fichier Excel. Fichiers disponibles : {files}")
    if not Path(name).suffix:
        name += ".xlsx"
    if Path(name).suffix.lower() != ".xlsx":
        raise ValueError(f"Seuls les fichiers .xlsx sont gérés (reçu : '{name}'). Fichiers disponibles : {files}")

    for candidate in files:
        if candidate == name or fold(candidate) == fold(name):
            return workspace() / candidate
    close = difflib.get_close_matches(fold(name), [fold(f) for f in files], n=1, cutoff=0.5)
    hint = f" Voulais-tu dire '{next(f for f in files if fold(f) == close[0])}' ?" if close else ""
    raise ValueError(f"Fichier '{name}' introuvable.{hint} Fichiers disponibles : {files}")


def load(path: Path) -> tuple[Workbook, Workbook]:
    """(classeur avec formules, classeur avec valeurs en cache). Mêmes feuilles, mêmes coordonnées."""
    try:
        return load_workbook(path), load_workbook(path, data_only=True)
    except (zipfile.BadZipFile, InvalidFileException, KeyError) as e:
        raise ValueError(f"'{path.name}' n'est pas un classeur .xlsx valide ({type(e).__name__}).") from e
    except PermissionError:
        raise ValueError(f"'{path.name}' est verrouillé : ferme-le dans Excel puis réessaie.") from None


def has_formulas(wb: Workbook) -> bool:
    return any(c.data_type == "f" for ws in wb.worksheets for row in ws.iter_rows() for c in row)


# Sauvegardes

def _backup_dir() -> Path:
    d = workspace() / ".backups"
    d.mkdir(exist_ok=True)
    return d


def _backup_pattern(path: Path) -> re.Pattern:
    return re.compile(rf"^{re.escape(path.stem)}\.\d{{8}}-\d{{6}}-\d{{6}}\.xlsx$")


def backups_of(path: Path) -> list[Path]:
    pat = _backup_pattern(path)
    return sorted(p for p in _backup_dir().iterdir() if pat.match(p.name))


def _make_backup(path: Path) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{int((time.time() % 1) * 1e6):06d}"
    dest = _backup_dir() / f"{path.stem}.{stamp}.xlsx"
    shutil.copy2(path, dest)
    for old in backups_of(path)[:-KEEP_BACKUPS]:
        old.unlink(missing_ok=True)
    return dest


def save(wb: Workbook, path: Path) -> None:
    """Sauvegarde de sécurité, puis écriture atomique (fichier temporaire + remplacement)."""
    backup = _make_backup(path)
    fd, tmp = tempfile.mkstemp(suffix=".xlsx", prefix=".tmp-", dir=path.parent)
    os.close(fd)
    try:
        wb.save(tmp)
        os.replace(tmp, path)
    except PermissionError:
        backup.unlink(missing_ok=True)                        # rien n'a changé : pas de backup inutile
        raise ValueError(f"Impossible d'écrire '{path.name}' : le fichier est ouvert dans Excel. "
                         "Ferme-le puis réessaie.") from None
    finally:
        Path(tmp).unlink(missing_ok=True)


def restore_last(path: Path) -> str | None:
    """Restaure la dernière sauvegarde (et la consomme). Retourne son horodatage, ou None."""
    backups = backups_of(path)
    if not backups:
        return None
    last = backups[-1]
    fd, tmp = tempfile.mkstemp(suffix=".xlsx", prefix=".tmp-", dir=path.parent)
    os.close(fd)
    try:
        shutil.copy2(last, tmp)
        os.replace(tmp, path)
    except PermissionError:
        raise ValueError(f"Impossible de restaurer '{path.name}' : fichier ouvert dans Excel.") from None
    finally:
        Path(tmp).unlink(missing_ok=True)
    last.unlink(missing_ok=True)
    m = re.search(r"\.(\d{8})-(\d{6})-", last.name)
    return f"{m.group(1)[6:]}/{m.group(1)[4:6]}/{m.group(1)[:4]} {m.group(2)[:2]}:{m.group(2)[2:4]}:{m.group(2)[4:]}"


# Recalcul des formules (optionnel)
#
# openpyxl écrit les formules mais ne les calcule pas : après une sauvegarde, les valeurs en cache
# des formules existantes disparaissent jusqu'à la prochaine ouverture dans Excel. Si LibreOffice est
# installé et AUSSI_EXCEL_RECALC=1, on le fait recalculer le fichier en arrière-plan.
# (Désactivé par défaut : LibreOffice réécrit tout le fichier et peut légèrement changer sa mise en forme.)

def recalc_enabled() -> bool:
    return os.environ.get("AUSSI_EXCEL_RECALC", "").lower() in {"1", "true", "yes", "oui"}


def _soffice() -> str | None:
    found = shutil.which("soffice") or shutil.which("libreoffice")
    if found:
        return found
    for p in (r"C:\Program Files\LibreOffice\program\soffice.exe",
              r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
        if Path(p).exists():
            return p
    return None


def recalculate(path: Path) -> bool:
    """Recalcule les formules avec LibreOffice. Retourne True si réussi (sinon le fichier est inchangé)."""
    exe = _soffice()
    if exe is None:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        profile = Path(tmp, "profile").as_uri()
        try:
            subprocess.run([exe, f"-env:UserInstallation={profile}", "--headless", "--calc",
                            "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", tmp, str(path)],
                           capture_output=True, timeout=90, check=True)
            out = Path(tmp) / path.name
            if not out.exists():
                return False
            os.replace(out, path) if out.parent == path.parent else shutil.copy2(out, path)
            return True
        except (subprocess.SubprocessError, OSError):
            return False
