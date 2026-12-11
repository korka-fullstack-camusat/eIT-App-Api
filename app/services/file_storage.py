"""
Stockage des pièces jointes (fichiers de mise au rebut, fiches de décharge signées).

Les fichiers sont écrits sur disque sous backend/uploads/<categorie>/ avec un nom
généré (uuid) ; le nom d'origine est conservé en base pour le téléchargement.
"""
import mimetypes
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse

UPLOAD_DIR = Path(__file__).parent.parent.parent / "uploads"

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".docx", ".doc"}
MAX_SIZE = 10 * 1024 * 1024  # 10 Mo


def save_upload(file: UploadFile, categorie: str) -> tuple[str, str]:
    """Enregistre le fichier et retourne (nom_stocke, nom_origine)."""
    original = Path(file.filename or "fichier").name
    ext = Path(original).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Format non accepté (PDF, JPG, PNG, DOC, DOCX uniquement)")
    content = file.file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(400, "Fichier trop volumineux (10 Mo maximum)")
    if not content:
        raise HTTPException(400, "Le fichier est vide")

    folder = UPLOAD_DIR / categorie
    folder.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{ext}"
    (folder / stored).write_bytes(content)
    return stored, original


def delete_upload(stored: str | None, categorie: str) -> None:
    if not stored:
        return
    path = UPLOAD_DIR / categorie / Path(stored).name
    if path.exists():
        path.unlink()


def file_response(stored: str | None, original: str | None, categorie: str, inline: bool = False) -> FileResponse:
    if not stored:
        raise HTTPException(404, "Aucun fichier joint")
    path = UPLOAD_DIR / categorie / Path(stored).name
    if not path.exists():
        raise HTTPException(404, "Fichier introuvable sur le serveur")
    media_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    return FileResponse(
        path, media_type=media_type, filename=original or path.name,
        content_disposition_type="inline" if inline else "attachment",
    )
