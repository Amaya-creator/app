"""Inscription (avec justificatifs), connexion, statut de validation et administrateurs."""

from __future__ import annotations

import re
from time import time

import streamlit as st

from . import db
from . import documents as D
from .i18n import t

ACCOUNT_TYPES = ("etudiant", "proprietaire")
_PHONE = re.compile(r"^(?:0|\+212|00212)[5-7]\d{8}$")

_CACHE = {}


def cached_get_conn():
    """Utilise la connexion en session_state (déjà mise en cache par db.get_conn)."""
    return db.get_conn()


def _get_cache(key: str):
    item = _CACHE.get(key)
    if not item:
        return None
    val, ts = item
    if time() - ts > 120:
        _CACHE.pop(key, None)
        return None
    return val


def _set_cache(key: str, val):
    _CACHE[key] = (val, time())
    return val


def clear_cache(prefix: str | None = None):
    if prefix is None:
        _CACHE.clear()
        return
    for k in list(_CACHE.keys()):
        if k.startswith(prefix):
            _CACHE.pop(k, None)


# --------------------------------------------------------------------------- #
# Utilitaires
# --------------------------------------------------------------------------- #
def current_user() -> dict | None:
    uid = st.session_state.get("user_id")
    if not uid:
        return None
    row = db.get_conn().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    return dict(row) if row else None


def _valid_email(email: str) -> bool:
    return re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", (email or "").strip().lower()) is not None


def normalize_phone(phone: str) -> str:
    return re.sub(r"[\s.\-()]", "", phone or "")


def valid_phone(phone: str) -> bool:
    """Numéro marocain : 05/06/07 + 8 chiffres, ou +212 / 00212."""
    return _PHONE.match(normalize_phone(phone)) is not None


def admin_emails() -> set[str]:
    """E-mails administrateurs : EDUDAR_ADMIN_EMAILS ou `admin_emails` dans secrets.toml."""
    raw = db.setting("admin_emails") or ""
    emails = {e.strip().lower() for e in raw.split(",") if e.strip()}
    if db.demo_mode():
        emails.add(db.DEMO_ADMIN_EMAIL)
    return emails


def is_admin(user: dict | None) -> bool:
    return bool(user) and (user.get("email") or "").lower() in admin_emails()


def can_publish(user: dict | None) -> bool:
    """Un propriétaire doit être validé pour publier ; un étudiant peut publier en attente."""
    if not user:
        return False
    return user.get("account_type") != "proprietaire" or user.get("status") == "valide"


def login(email: str, password: str) -> tuple[bool, str]:
    conn = db.get_conn()
    row = conn.execute(
        "SELECT * FROM users WHERE lower(email) = ?", ((email or "").strip().lower(),)
    ).fetchone()
    if not row or not db.check_password(password, row["password_hash"]):
        return False, t("a.err_credentials")
    st.session_state["user_id"] = row["id"]
    return True, t("a.welcome", name=row["full_name"])


def register(
    account_type: str,
    first_name: str,
    last_name: str,
    email: str,
    phone: str,
    password: str,
    password2: str,
    docs: dict[str, tuple[str, object]],
    university: str | None = None,
    city: str | None = None,
    skip_verification: bool = False,
) -> tuple[bool, list[str]]:
    """Crée un compte « en attente » avec ses justificatifs.

    `docs` : {emplacement: (type de document, fichier téléversé)} — voir documents.SLOTS.
    `skip_verification` : justificatifs facultatifs et compte validé immédiatement.
    Retourne (succès, messages) : le message de bienvenue, ou la liste des erreurs.
    """
    if account_type not in ACCOUNT_TYPES:
        return False, [t("a.err_type")]
    first_name = (first_name or "").strip()
    last_name = (last_name or "").strip()
    email = (email or "").strip().lower()
    phone = normalize_phone(phone)

    errors = []
    if len(first_name) < 2:
        errors.append(t("a.err_first"))
    if len(last_name) < 2:
        errors.append(t("a.err_last"))
    if not _valid_email(email):
        errors.append(t("a.err_email"))
    if not valid_phone(phone):
        errors.append(t("a.err_phone"))
    if len(password or "") < 6:
        errors.append(t("a.err_short"))
    elif password != password2:
        errors.append(t("a.err_match"))

    slots = D.SLOTS[account_type]
    to_store = []
    for slot, kinds in slots.items():
        kind, uploaded = docs.get(slot, (None, None))
        if skip_verification and uploaded is None:
            continue          # vérification passée : document facultatif
        if kind not in kinds or uploaded is None:
            errors.append(t("d.err_slot", slot=t(f"d.slot.{slot}")))
            continue
        to_store.append((slot, kind, uploaded))
        try:
            D.check(uploaded)
        except D.DocumentError as e:
            errors.append(t(e.key, name=e.name))

    conn = db.get_conn()
    if conn.execute("SELECT 1 FROM users WHERE lower(email) = ?", (email,)).fetchone():
        errors.append(t("a.err_exists"))
    if errors:
        return False, errors

    full_name = f"{first_name} {last_name}"
    status, verified = ("valide", 1) if skip_verification else ("en_attente", 0)
    written = []
    try:
        cur = conn.execute(
            """INSERT INTO users (full_name, first_name, last_name, email, password_hash, phone,
                                  university, city, account_type, status, is_verified, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (full_name, first_name, last_name, email, db.hash_password(password), phone,
             university if account_type == "etudiant" else None, city, account_type,
             status, verified, db.now()),
        )
        user_id = cur.lastrowid
        for slot, kind, uploaded in to_store:
            written.append(D.store(conn, user_id, slot, kind, uploaded))
        conn.commit()
    except Exception:
        conn.rollback()
        for name in written:
            D._unlink(name)
        raise

    st.session_state["user_id"] = user_id
    return True, [t("a.welcome", name=full_name)]


def logout() -> None:
    st.session_state.pop("user_id", None)


def delete_account(user_id: int) -> None:
    D.delete_all(user_id)
    conn = db.get_conn()
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    logout()


# --------------------------------------------------------------------------- #
# Validation des comptes (administrateurs)
# --------------------------------------------------------------------------- #
def list_accounts(status: str | None = None) -> list[dict]:
    sql = "SELECT * FROM users"
    params: tuple = ()
    if status:
        sql += " WHERE status = ?"
        params = (status,)
    rows = db.get_conn().execute(sql + " ORDER BY created_at ASC", params).fetchall()
    return [dict(r) for r in rows]


def review(admin: dict | None, user_id: int, approve: bool, reason: str = "") -> None:
    """Valide ou refuse un compte. Le motif est obligatoire en cas de refus."""
    if not is_admin(admin):
        raise PermissionError("admin only")
    reason = (reason or "").strip()
    if not approve and not reason:
        raise ValueError("reason required")
    conn = db.get_conn()
    if approve:
        conn.execute(
            """UPDATE users SET status = 'valide', is_verified = 1, rejection_reason = NULL,
                                reviewed_at = ?, reviewed_by = ? WHERE id = ?""",
            (db.now(), admin["id"], user_id),
        )
    else:
        conn.execute(
            """UPDATE users SET status = 'refuse', is_verified = 0, rejection_reason = ?,
                                reviewed_at = ?, reviewed_by = ? WHERE id = ?""",
            (reason, db.now(), admin["id"], user_id),
        )
    conn.commit()
