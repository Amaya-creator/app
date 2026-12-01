"""Messagerie directe autour d'une annonce (aucun intermédiaire).

Une conversation relie une annonce, son auteur et un étudiant validé qui l'a contacté.
Toutes les fonctions de lecture et d'écriture vérifient que l'utilisateur est l'un des
deux participants : la page n'est pas la seule barrière.
"""

from __future__ import annotations

from . import db

MAX_LEN = 2000


class MessagingError(PermissionError):
    """Action refusée. `key` est une clé i18n."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def _pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


# --------------------------------------------------------------------------- #
# Droits
# --------------------------------------------------------------------------- #
def start_error(user: dict | None, listing: dict | None) -> str | None:
    """Pourquoi `user` ne peut pas ouvrir une conversation sur `listing` (clé i18n), ou None."""
    if not user:
        return "m.err_login"
    if not listing or listing.get("status") != "active":
        return "m.listing_gone"
    if listing["owner_id"] == user["id"]:
        return "m.err_self"
    if user.get("account_type") != "etudiant":
        return "m.err_owner"
    if user.get("status") != "valide":
        return "m.err_pending"
    return None


def can_access(conversation_id: int, user_id: int) -> bool:
    row = db.get_conn().execute(
        "SELECT user1_id, user2_id FROM conversations WHERE id = ?", (conversation_id,)
    ).fetchone()
    return bool(row) and user_id in (row["user1_id"], row["user2_id"])


def _require(conversation_id: int, user_id: int) -> None:
    if not can_access(conversation_id, user_id):
        raise MessagingError("m.err_forbidden")


def _clean(body: str) -> str:
    body = (body or "").strip()
    if not body:
        raise MessagingError("m.err_empty")
    if len(body) > MAX_LEN:
        raise MessagingError("m.err_long")
    return body


# --------------------------------------------------------------------------- #
# Écriture
# --------------------------------------------------------------------------- #
def find_conversation(listing_id: int, user_id: int) -> int | None:
    """Conversation existante entre `user_id` et l'auteur de l'annonce."""
    owner = db.get_conn().execute(
        "SELECT owner_id FROM listings WHERE id = ?", (listing_id,)
    ).fetchone()
    if not owner or owner["owner_id"] == user_id:
        return None
    u1, u2 = _pair(user_id, owner["owner_id"])
    row = db.get_conn().execute(
        "SELECT id FROM conversations WHERE listing_id = ? AND user1_id = ? AND user2_id = ?",
        (listing_id, u1, u2),
    ).fetchone()
    return row["id"] if row else None


def start(user: dict, listing: dict, body: str) -> int:
    """Premier message d'un étudiant sur une annonce : crée la conversation si besoin.

    L'interlocuteur est toujours l'auteur de l'annonce, lu en base.
    """
    existing = find_conversation(listing["id"], user["id"])
    if existing:
        send(user["id"], existing, body)
        return existing
    error = start_error(user, listing)
    if error:
        raise MessagingError(error)
    body = _clean(body)
    u1, u2 = _pair(user["id"], listing["owner_id"])
    conn = db.get_conn()
    cur = conn.execute(
        "INSERT INTO conversations (listing_id, user1_id, user2_id, created_at) VALUES (?,?,?,?)",
        (listing["id"], u1, u2, db.now()),
    )
    conn.execute(
        "INSERT INTO messages (conversation_id, sender_id, body, is_read, created_at) "
        "VALUES (?,?,?,0,?)",
        (cur.lastrowid, user["id"], body, db.now()),
    )
    conn.commit()
    return cur.lastrowid


def send(user_id: int, conversation_id: int, body: str) -> None:
    """Réponse dans une conversation existante (les deux participants peuvent répondre)."""
    _require(conversation_id, user_id)
    body = _clean(body)
    conn = db.get_conn()
    conn.execute(
        "INSERT INTO messages (conversation_id, sender_id, body, is_read, created_at) "
        "VALUES (?,?,?,0,?)",
        (conversation_id, user_id, body, db.now()),
    )
    conn.commit()


def mark_read(conversation_id: int, user_id: int) -> None:
    _require(conversation_id, user_id)
    conn = db.get_conn()
    conn.execute(
        "UPDATE messages SET is_read = 1 WHERE conversation_id = ? AND sender_id != ? "
        "AND is_read = 0",
        (conversation_id, user_id),
    )
    conn.commit()


# --------------------------------------------------------------------------- #
# Lecture
# --------------------------------------------------------------------------- #
def messages_of(conversation_id: int, user_id: int) -> list[dict]:
    _require(conversation_id, user_id)
    rows = db.get_conn().execute(
        """SELECT m.*, u.full_name AS sender_name
           FROM messages m JOIN users u ON u.id = m.sender_id
           WHERE m.conversation_id = ? ORDER BY m.created_at ASC, m.id ASC""",
        (conversation_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def list_conversations(user_id: int) -> list[dict]:
    rows = db.get_conn().execute(
        """SELECT c.*, l.title AS listing_title, l.city AS listing_city, l.status AS listing_status,
                  l.owner_id AS listing_owner_id,
                  u.full_name AS other_name, u.id AS other_id, u.is_verified AS other_verified,
                  u.account_type AS other_type,
                  (SELECT body FROM messages m WHERE m.conversation_id = c.id
                     ORDER BY m.created_at DESC, m.id DESC LIMIT 1) AS last_body,
                  (SELECT created_at FROM messages m WHERE m.conversation_id = c.id
                     ORDER BY m.created_at DESC, m.id DESC LIMIT 1) AS last_at,
                  (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id
                     AND m.sender_id != ? AND m.is_read = 0) AS unread
           FROM conversations c
           JOIN users   u ON u.id = CASE WHEN c.user1_id = ? THEN c.user2_id ELSE c.user1_id END
           JOIN listings l ON l.id = c.listing_id
           WHERE c.user1_id = ? OR c.user2_id = ?
           ORDER BY COALESCE(last_at, c.created_at) DESC""",
        (user_id, user_id, user_id, user_id),
    ).fetchall()
    return [dict(r) for r in rows]


def unread_total(user_id: int) -> int:
    return db.get_conn().execute(
        """SELECT COUNT(*) c FROM messages m JOIN conversations c ON c.id = m.conversation_id
           WHERE (c.user1_id = ? OR c.user2_id = ?) AND m.sender_id != ? AND m.is_read = 0""",
        (user_id, user_id, user_id),
    ).fetchone()["c"]
