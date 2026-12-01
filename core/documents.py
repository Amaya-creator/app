"""Justificatifs d'inscription (carte d'étudiant, CIN, titre de propriété…).

Les fichiers sont chiffrés (Fernet) et stockés dans `data/private_docs/`, un dossier
jamais servi par Streamlit. Ils ne sont relus que par `read_for_admin`, qui exige un
administrateur : aucun utilisateur, même le propriétaire du document, ne peut les revoir.
"""

from __future__ import annotations

import re
import secrets
import sqlite3

from cryptography.fernet import Fernet, InvalidToken

from . import db
from .db import DATA_DIR

DOCS_DIR = DATA_DIR / "private_docs"
KEY_FILE = DATA_DIR / ".docs_key"
MAX_SIZE = 5 * 1024 * 1024
UPLOAD_TYPES = ["pdf", "jpg", "jpeg", "png"]
_NAME = re.compile(r"^[a-f0-9]{32}\.bin$")

# Emplacements exigés par type de compte -> types de document acceptés pour chacun
SLOTS: dict[str, dict[str, tuple[str, ...]]] = {
    "etudiant": {
        "justif_etudiant": ("carte_etudiant", "attestation"),
    },
    "proprietaire": {
        "cin_recto": ("cin_recto",),
        "cin_verso": ("cin_verso",),
        "justif_logement": ("titre_propriete", "facture", "mandat"),
    },
}


class DocumentError(ValueError):
    """Fichier refusé. `key` est une clé i18n, `name` le nom du fichier."""

    def __init__(self, key: str, name: str = ""):
        super().__init__(key)
        self.key = key
        self.name = name


# --------------------------------------------------------------------------- #
# Chiffrement
# --------------------------------------------------------------------------- #
def key_is_configured() -> bool:
    """La clé vient-elle de la configuration (et non du fichier généré localement) ?"""
    return bool(db.setting("docs_key"))


def _fernet() -> Fernet:
    key = db.setting("docs_key")
    if not key:
        # Repli local : clé générée une fois à côté de la base. À remplacer en production
        # par EDUDAR_DOCS_KEY / docs_key dans secrets.toml (voir README).
        if not KEY_FILE.exists():
            KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
            KEY_FILE.write_bytes(Fernet.generate_key())
        key = KEY_FILE.read_text().strip()
    return Fernet(key.encode() if isinstance(key, str) else key)


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def detect_mime(data: bytes) -> str | None:
    """Type réel du fichier d'après sa signature (l'extension n'est pas fiable)."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


def check(uploaded) -> tuple[bytes, str]:
    """Contrôle un fichier téléversé. Retourne (contenu, type) ou lève DocumentError."""
    if uploaded is None:
        raise DocumentError("d.err_missing")
    data = uploaded.getvalue()
    if len(data) > MAX_SIZE:
        raise DocumentError("d.err_size", uploaded.name)
    mime = detect_mime(data)
    if mime is None:
        raise DocumentError("d.err_type", uploaded.name)
    return data, mime


# --------------------------------------------------------------------------- #
# Écriture
# --------------------------------------------------------------------------- #
def store(conn: sqlite3.Connection, user_id: int, slot: str, kind: str, uploaded) -> str:
    """Chiffre et enregistre un document, en remplaçant celui du même emplacement.

    N'appelle pas `commit` : l'appelant valide la transaction. Retourne le nom du
    fichier écrit (à supprimer par l'appelant si la transaction échoue).
    """
    data, mime = check(uploaded)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    name = secrets.token_hex(16) + ".bin"
    (DOCS_DIR / name).write_bytes(_fernet().encrypt(data))

    old = conn.execute(
        "SELECT id, stored_name FROM user_documents WHERE user_id = ? AND slot = ?",
        (user_id, slot),
    ).fetchall()
    for row in old:
        conn.execute("DELETE FROM user_documents WHERE id = ?", (row["id"],))
        _unlink(row["stored_name"])

    conn.execute(
        """INSERT INTO user_documents (user_id, slot, kind, stored_name, original_name,
                                       mime, size, uploaded_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (user_id, slot, kind, name, (uploaded.name or "")[:120], mime, len(data), db.now()),
    )
    return name


def resubmit(user_id: int, slot: str, kind: str, uploaded) -> None:
    """Nouveau document envoyé par l'utilisateur : le compte repasse en attente."""
    conn = db.get_conn()
    user = conn.execute("SELECT account_type, status FROM users WHERE id = ?",
                        (user_id,)).fetchone()
    if not user or user["status"] == "valide":
        raise DocumentError("d.err_locked")
    if kind not in SLOTS.get(user["account_type"], {}).get(slot, ()):
        raise DocumentError("d.err_missing")
    name = None
    try:
        name = store(conn, user_id, slot, kind, uploaded)
        conn.execute("UPDATE users SET status = 'en_attente', is_verified = 0 WHERE id = ?",
                     (user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        if name:
            _unlink(name)
        raise


def _unlink(name: str) -> None:
    if name and _NAME.match(name):
        (DOCS_DIR / name).unlink(missing_ok=True)


def delete_all(user_id: int) -> None:
    """Supprime les fichiers d'un utilisateur (les lignes partent avec ON DELETE CASCADE)."""
    rows = db.get_conn().execute(
        "SELECT stored_name FROM user_documents WHERE user_id = ?", (user_id,)
    ).fetchall()
    for row in rows:
        _unlink(row["stored_name"])


# --------------------------------------------------------------------------- #
# Lecture
# --------------------------------------------------------------------------- #
def list_for(user_id: int) -> list[dict]:
    """Métadonnées des documents (sans contenu) — sûres à afficher au titulaire."""
    rows = db.get_conn().execute(
        "SELECT id, slot, kind, original_name, mime, size, uploaded_at "
        "FROM user_documents WHERE user_id = ? ORDER BY id",
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def missing_slots(user: dict) -> list[str]:
    have = {d["slot"] for d in list_for(user["id"])}
    return [s for s in SLOTS.get(user.get("account_type"), {}) if s not in have]


def read_for_admin(viewer: dict | None, doc_id: int) -> tuple[bytes, str, str] | None:
    """Contenu déchiffré d'un document : (octets, type, nom). Réservé aux administrateurs."""
    from . import auth   # import local : auth importe déjà ce module

    if not auth.is_admin(viewer):
        raise PermissionError("admin only")
    row = db.get_conn().execute(
        "SELECT stored_name, mime, original_name FROM user_documents WHERE id = ?", (doc_id,)
    ).fetchone()
    if not row or not _NAME.match(row["stored_name"]):
        return None
    path = DOCS_DIR / row["stored_name"]
    if not path.exists():
        return None
    try:
        data = _fernet().decrypt(path.read_bytes())
    except InvalidToken:
        return None
    return data, row["mime"], row["original_name"] or row["stored_name"]
