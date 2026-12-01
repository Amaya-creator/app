"""Avis et notes sur les annonces de logement.

Un avis est réservé à un étudiant validé qui a échangé avec le propriétaire au sujet de
l'annonce (conversation existante, propriétaire ayant répondu). Un seul avis par étudiant
et par annonce, modifiable par son auteur. Le propriétaire répond une seule fois ; un
administrateur peut masquer un avis signalé. Toutes les règles sont vérifiées ici, la page
n'est pas la seule barrière.
"""

from __future__ import annotations

from . import auth, db
from . import messaging as M

# (clé, colonne) : propreté, rapport qualité/prix, proximité de l'établissement, sérieux du propriétaire
CRITERIA = [
    ("cleanliness", "r_cleanliness"),
    ("value", "r_value"),
    ("proximity", "r_proximity"),
    ("owner", "r_owner"),
]
CRITERIA_KEYS = [k for k, _ in CRITERIA]
COMMENT_MAX = 500
REASONS_KEYS = ["rv.r.abusif", "rv.r.faux", "rv.r.horsujet", "r.other"]

# Note de référence pour lisser la moyenne : un seul avis ne fait pas bondir le score
PRIOR_RATING = 3.5
PRIOR_WEIGHT = 3
SCORE_PER_STAR = 8           # points de fiabilité par étoile d'écart avec la note de référence

_OVERALL = "((r_cleanliness + r_value + r_proximity + r_owner) / 4.0)"


class ReviewError(PermissionError):
    """Action refusée. `key` est une clé i18n."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


# --------------------------------------------------------------------------- #
# Droits
# --------------------------------------------------------------------------- #
def review_error(user: dict | None, listing: dict | None) -> str | None:
    """Pourquoi `user` ne peut pas noter `listing` (clé i18n), ou None s'il le peut."""
    if not user:
        return "rv.err_login"
    if not listing or listing.get("status") == "supprime":
        return "m.listing_gone"
    if listing["owner_id"] == user["id"]:
        return "rv.err_self"
    if listing.get("offer") != "propose":
        return "rv.err_cherche"          # une recherche de colocataire n'a pas de logement à noter
    if user.get("account_type") != "etudiant":
        return "rv.err_student"
    if user.get("status") != "valide":
        return "m.err_pending"
    conv = M.find_conversation(listing["id"], user["id"])
    if not conv:
        return "rv.err_no_conv"
    answered = db.get_conn().execute(
        "SELECT 1 FROM messages WHERE conversation_id = ? AND sender_id = ?",
        (conv, listing["owner_id"]),
    ).fetchone()
    return None if answered else "rv.err_no_reply"


# --------------------------------------------------------------------------- #
# Notes et moyennes
# --------------------------------------------------------------------------- #
def overall(review: dict) -> float:
    return sum(review[col] for _, col in CRITERIA) / len(CRITERIA)


def smoothed(avg: float, n: int) -> float:
    """Moyenne tirée vers la note de référence quand il y a peu d'avis."""
    return (avg * n + PRIOR_RATING * PRIOR_WEIGHT) / (n + PRIOR_WEIGHT)


def score_adjustment(avg: float | None, n: int | None) -> int:
    """Points ajoutés (ou retirés) au score de fiabilité d'une annonce ; 0 sans avis."""
    if not n or avg is None:
        return 0
    return round((smoothed(avg, n) - PRIOR_RATING) * SCORE_PER_STAR)


def stats(listing_id: int) -> dict:
    """{'count', 'avg', 'criteria': {clé: moyenne}} sur les avis visibles."""
    cols = ", ".join(f"AVG({col}) AS {key}" for key, col in CRITERIA)
    row = db.get_conn().execute(
        f"SELECT COUNT(*) AS n, AVG({_OVERALL}) AS avg, {cols} FROM reviews "
        "WHERE listing_id = ? AND status = 'visible'",
        (listing_id,),
    ).fetchone()
    return {
        "count": row["n"],
        "avg": row["avg"],
        "criteria": {key: row[key] for key in CRITERIA_KEYS},
    }


# --------------------------------------------------------------------------- #
# Lecture
# --------------------------------------------------------------------------- #
_SELECT = """
    SELECT r.*, COALESCE(NULLIF(u.first_name, ''), u.full_name) AS author_name,
           l.title AS listing_title, l.owner_id AS owner_id
    FROM reviews r
    JOIN users u ON u.id = r.author_id
    JOIN listings l ON l.id = r.listing_id
"""


def _first_name(row: dict) -> dict:
    row["author_name"] = (row["author_name"] or "").split(" ")[0]
    return row


def for_listing(listing_id: int) -> list[dict]:
    """Avis visibles, du plus récent au plus ancien."""
    rows = db.get_conn().execute(
        _SELECT + " WHERE r.listing_id = ? AND r.status = 'visible' "
        "ORDER BY r.created_at DESC, r.id DESC",
        (listing_id,),
    ).fetchall()
    return [_first_name(dict(r)) for r in rows]


def of_author(listing_id: int, author_id: int) -> dict | None:
    """L'avis d'un étudiant sur une annonce, même masqué (pour qu'il le retrouve)."""
    row = db.get_conn().execute(
        _SELECT + " WHERE r.listing_id = ? AND r.author_id = ?", (listing_id, author_id)
    ).fetchone()
    return _first_name(dict(row)) if row else None


def has_reported(reporter_id: int, review_id: int) -> bool:
    return db.get_conn().execute(
        "SELECT 1 FROM review_reports WHERE reporter_id = ? AND review_id = ?",
        (reporter_id, review_id),
    ).fetchone() is not None


# --------------------------------------------------------------------------- #
# Écriture
# --------------------------------------------------------------------------- #
def save_review(user: dict, listing: dict, ratings: dict[str, int | None],
                comment: str = "") -> None:
    """Crée ou modifie l'avis de `user` sur `listing` (un seul par étudiant et par annonce)."""
    error = review_error(user, listing)
    if error:
        raise ReviewError(error)
    values = []
    for key in CRITERIA_KEYS:
        v = ratings.get(key)
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 5:
            raise ReviewError("rv.err_rating")
        values.append(v)
    comment = (comment or "").strip()
    if len(comment) > COMMENT_MAX:
        raise ReviewError("rv.err_comment")

    conn = db.get_conn()
    if of_author(listing["id"], user["id"]):
        # La modération (statut) et la réponse du propriétaire sont conservées
        conn.execute(
            """UPDATE reviews SET r_cleanliness=?, r_value=?, r_proximity=?, r_owner=?,
                                  comment=?, updated_at=?
               WHERE listing_id = ? AND author_id = ?""",
            (*values, comment or None, db.now(), listing["id"], user["id"]),
        )
    else:
        conn.execute(
            """INSERT INTO reviews (listing_id, author_id, r_cleanliness, r_value, r_proximity,
                                    r_owner, comment, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (listing["id"], user["id"], *values, comment or None, db.now()),
        )
    conn.commit()


def reply(user: dict, review_id: int, text: str) -> None:
    """Réponse du propriétaire de l'annonce : une seule par avis."""
    conn = db.get_conn()
    row = conn.execute(
        "SELECT r.owner_reply, l.owner_id FROM reviews r JOIN listings l ON l.id = r.listing_id "
        "WHERE r.id = ? AND r.status = 'visible'",
        (review_id,),
    ).fetchone()
    if not row or not user or row["owner_id"] != user["id"]:
        raise ReviewError("rv.err_forbidden")
    if row["owner_reply"]:
        raise ReviewError("rv.err_reply_exists")
    text = (text or "").strip()
    if not 1 <= len(text) <= COMMENT_MAX:
        raise ReviewError("rv.err_reply")
    conn.execute("UPDATE reviews SET owner_reply = ?, owner_reply_at = ? WHERE id = ?",
                 (text, db.now(), review_id))
    conn.commit()


def report(user: dict | None, review_id: int, reason: str) -> None:
    """Signale un avis (une seule fois par personne ; pas son propre avis)."""
    if not user:
        raise ReviewError("rv.err_login")
    if reason not in REASONS_KEYS:
        raise ReviewError("rv.err_forbidden")
    conn = db.get_conn()
    row = conn.execute(
        "SELECT author_id FROM reviews WHERE id = ? AND status = 'visible'", (review_id,)
    ).fetchone()
    if not row or row["author_id"] == user["id"]:
        raise ReviewError("rv.err_forbidden")
    conn.execute(
        "INSERT OR IGNORE INTO review_reports (review_id, reporter_id, reason, status, created_at) "
        "VALUES (?,?,?,?,?)",
        (review_id, user["id"], reason, "ouvert", db.now()),
    )
    conn.commit()


# --------------------------------------------------------------------------- #
# Modération (administrateur)
# --------------------------------------------------------------------------- #
def _require_admin(admin: dict | None) -> None:
    if not auth.is_admin(admin):
        raise ReviewError("rv.err_forbidden")


def reported(admin: dict | None) -> list[dict]:
    """Avis visibles ayant au moins un signalement ouvert, avec leurs motifs."""
    _require_admin(admin)
    conn = db.get_conn()
    rows = conn.execute(
        _SELECT + " WHERE r.status = 'visible' AND EXISTS ("
        "SELECT 1 FROM review_reports x WHERE x.review_id = r.id AND x.status = 'ouvert') "
        "ORDER BY r.created_at DESC"
    ).fetchall()
    out = []
    for r in rows:
        d = _first_name(dict(r))
        d["reasons"] = [x["reason"] for x in conn.execute(
            "SELECT reason FROM review_reports WHERE review_id = ? AND status = 'ouvert'", (d["id"],))]
        out.append(d)
    return out


def hidden(admin: dict | None) -> list[dict]:
    _require_admin(admin)
    rows = db.get_conn().execute(
        _SELECT + " WHERE r.status = 'masque' ORDER BY r.created_at DESC"
    ).fetchall()
    return [_first_name(dict(r)) for r in rows]


def set_hidden(admin: dict | None, review_id: int, hide: bool) -> None:
    """Masque (ou rétablit) un avis ; ses signalements sont alors considérés comme traités."""
    _require_admin(admin)
    conn = db.get_conn()
    conn.execute("UPDATE reviews SET status = ? WHERE id = ?",
                 ("masque" if hide else "visible", review_id))
    conn.execute("UPDATE review_reports SET status = 'traite' WHERE review_id = ?", (review_id,))
    conn.commit()


def dismiss_reports(admin: dict | None, review_id: int) -> None:
    """L'avis est jugé conforme : on garde l'avis et on clôt ses signalements."""
    _require_admin(admin)
    conn = db.get_conn()
    conn.execute("UPDATE review_reports SET status = 'traite' WHERE review_id = ?", (review_id,))
    conn.commit()
