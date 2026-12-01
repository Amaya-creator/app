"""Recherche, publication et gestion des annonces."""

from __future__ import annotations

import json
from datetime import datetime

import streamlit as st

from . import db, images, premium, reviews
from .i18n import t

TYPE_ICONS = {
    "Studio": "🏠",
    "Chambre": "🛏️",
    "Appartement": "🏢",
    "Colocation": "👥",
    "Dortoir": "🛌",
    "Riad / Villa partagée": "🌿",
}

MAX_TRUST_PENALTY = 40


# --------------------------------------------------------------------------- #
# Score de fiabilité
# --------------------------------------------------------------------------- #
def trust_score(listing: dict, open_reports: int | None = None) -> int:
    """0-100. Pénalise les annonces signalées, récompense les comptes vérifiés."""
    conn = db.get_conn()
    if open_reports is None:
        open_reports = conn.execute(
            "SELECT COUNT(*) c FROM reports WHERE listing_id = ? AND status = 'ouvert'",
            (listing["id"],),
        ).fetchone()["c"]

    owner = conn.execute(
        "SELECT is_verified, account_type FROM users WHERE id = ?", (listing["owner_id"],)
    ).fetchone()

    score = 60
    if owner and owner["is_verified"]:
        score += 22          # compte validé par un administrateur (justificatifs contrôlés)
    if listing.get("contact_phone"):
        score += 8
    if listing.get("image_url") or listing.get("images") not in (None, "[]", []):
        score += 5
    if (listing.get("description") or "") and len(listing["description"]) > 90:
        score += 5
    score -= min(open_reports * 20, MAX_TRUST_PENALTY)
    # Avis des étudiants : note lissée, de -20 à +12 points environ (0 sans avis)
    score += reviews.score_adjustment(listing.get("review_avg"), listing.get("review_count"))
    return max(5, min(100, score))


def trust_color(score: int) -> str:
    if score >= 75:
        return "#16a34a"
    if score >= 50:
        return "#f59e0b"
    return "#dc2626"


# --------------------------------------------------------------------------- #
# Requêtes
# --------------------------------------------------------------------------- #
def _base_query() -> str:
    # Note moyenne et nombre d'avis visibles : une seule requête pour toutes les cartes
    return """
        SELECT l.*, u.full_name AS owner_name, u.is_verified AS owner_verified,
               u.account_type AS owner_type, u.university AS owner_university,
               rs.review_count AS review_count, rs.review_avg AS review_avg,
               (l.featured = 1 AND u.premium_plan = 'plus') AS is_featured
        FROM listings l
        JOIN users u ON u.id = l.owner_id
        LEFT JOIN (
            SELECT listing_id, COUNT(*) AS review_count,
                   AVG((r_cleanliness + r_value + r_proximity + r_owner) / 4.0) AS review_avg
            FROM reviews WHERE status = 'visible' GROUP BY listing_id
        ) rs ON rs.listing_id = l.id
    """


def _decode(row) -> dict:
    d = dict(row)
    for key in ("images", "amenities"):
        try:
            d[key] = list(json.loads(d.get(key) or "[]"))
        except (TypeError, ValueError):
            d[key] = []
    return d


def list_listings(
    city: str | None = None,
    quartier: str | None = None,
    listing_type: str | None = None,
    offer: str | None = None,
    max_price: int | None = None,
    gender: str | None = None,
    furnished: bool = False,
    charges: bool = False,
    query: str | None = None,
    sort: str = "new",
    include_inactive: bool = False,
) -> list[dict]:
    sql = [_base_query(), " WHERE l.status != 'supprime'"]
    params: list = []
    if not include_inactive:
        sql.append("AND l.status = 'active'")
    if city:
        sql.append("AND l.city = ?")
        params.append(city)
    if quartier:
        sql.append("AND l.quartier = ?")
        params.append(quartier)
    if listing_type:
        sql.append("AND l.listing_type = ?")
        params.append(listing_type)
    if offer:
        sql.append("AND l.offer = ?")
        params.append(offer)
    if max_price is not None:
        sql.append("AND l.price_mad <= ?")
        params.append(max_price)
    if gender and gender != "Tous":
        sql.append("AND l.gender_pref IN (?, 'Tous')")
        params.append(gender)
    if furnished:
        sql.append("AND l.furnished = 1")
    if charges:
        sql.append("AND l.charges_incl = 1")
    if query:
        like = f"%{query.strip()}%"
        sql.append("AND (l.title LIKE ? OR l.description LIKE ? OR l.quartier LIKE ? "
                   "OR l.university LIKE ? OR l.city LIKE ?)")
        params += [like] * 5

    order = {
        "new": "l.created_at DESC",
        "price_asc": "l.price_mad ASC",
        "price_desc": "l.price_mad DESC",
        "popular": "l.views DESC",
        # Moyenne lissée (peu d'avis = proche de la note de référence), sans avis en dernier
        "best": f"(rs.review_count IS NULL), "
                f"(COALESCE(rs.review_avg * rs.review_count, 0) + {reviews.PRIOR_RATING} * "
                f"{reviews.PRIOR_WEIGHT}) / (COALESCE(rs.review_count, 0) + {reviews.PRIOR_WEIGHT}) DESC, "
                "rs.review_count DESC, l.created_at DESC",
    }.get(sort, "l.created_at DESC")

    # Annonces mises en avant (propriétaire Premium) toujours en tête, quel que soit le tri
    rows = db.get_conn().execute(" ".join(sql) + f" ORDER BY is_featured DESC, {order}",
                                 params).fetchall()
    return [_decode(r) for r in rows]


def get_listing(listing_id: int, include_inactive: bool = False) -> dict | None:
    """Annonce en ligne ; `include_inactive` ajoute les louées et retirées.
    Les annonces supprimées ne sont jamais renvoyées."""
    sql = _base_query() + " WHERE l.id = ? AND l.status != 'supprime'"
    if not include_inactive:
        sql += " AND l.status = 'active'"
    row = db.get_conn().execute(sql, (listing_id,)).fetchone()
    return _decode(row) if row else None


def count_stats() -> dict:
    conn = db.get_conn()
    return {
        "listings": conn.execute("SELECT COUNT(*) c FROM listings WHERE status='active'").fetchone()["c"],
        "cities": conn.execute("SELECT COUNT(DISTINCT city) c FROM listings "
                               "WHERE status != 'supprime'").fetchone()["c"],
        "verified": conn.execute("SELECT COUNT(*) c FROM users WHERE is_verified=1").fetchone()["c"],
        "reports": conn.execute("SELECT COUNT(*) c FROM reports").fetchone()["c"],
    }


# --------------------------------------------------------------------------- #
# Droits
# --------------------------------------------------------------------------- #
def offer_for(user: dict | None) -> str | None:
    """Annonce qu'un compte peut créer : logement (propriétaire validé) ou
    « je cherche un colocataire » (étudiant). None si aucune."""
    if not user:
        return None
    if user.get("account_type") == "proprietaire":
        return "propose" if user.get("status") == "valide" else None
    return "cherche"


def _owner(owner_id: int) -> dict | None:
    row = db.get_conn().execute(
        "SELECT id, account_type, status, premium_plan FROM users WHERE id = ?", (owner_id,)
    ).fetchone()
    return dict(row) if row else None


def _set_featured(listing_id: int, owner: dict | None, data: dict) -> None:
    """« Mettre en avant » : option réservée aux propriétaires Premium (vérifiée ici, pas
    seulement dans le formulaire). Sans Premium, la valeur déjà enregistrée n'est pas modifiée."""
    if not premium.can_feature(owner):
        return
    conn = db.get_conn()
    conn.execute("UPDATE listings SET featured = ? WHERE id = ?",
                 (int(bool(data.get("featured"))), listing_id))
    conn.commit()


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def validate(data: dict, offer: str, n_photos: int, bad_files: list[str],
             current_type: str | None = None, current_city: str | None = None) -> list[str]:
    """Messages d'erreur (traduits). Une annonce de logement exige plus de champs et
    au moins une photo ; une recherche de colocataire peut s'en passer."""
    errors = []
    if len((data.get("title") or "").strip()) < 6:
        errors.append(t("p.err_title"))
    if data.get("listing_type") not in db.LISTING_TYPES + ([current_type] if current_type else []):
        errors.append(t("p.err_type"))
    if data.get("city") not in db.CITIES + ([current_city] if current_city else []):
        errors.append(t("p.err_city"))
    if not (data.get("quartier") or "").strip():
        errors.append(t("p.err_quartier"))
    if not data.get("price_mad") or data["price_mad"] <= 0:
        errors.append(t("p.err_price"))
    if not data.get("available_from"):
        errors.append(t("p.err_dispo"))
    if len((data.get("description") or "").strip()) < 30:
        errors.append(t("p.err_desc"))
    if not set(data.get("amenities") or []) <= set(db.AMENITIES):
        errors.append(t("p.err_amenities"))
    if offer == "propose":
        if len((data.get("address") or "").strip()) < 5:
            errors.append(t("p.err_address"))
        if data.get("deposit_mad") is None or data["deposit_mad"] < 0:
            errors.append(t("p.err_deposit"))
        if not data.get("surface"):
            errors.append(t("p.err_surface"))
        if not data.get("rooms"):
            errors.append(t("p.err_rooms"))
    for name in bad_files:
        errors.append(t("p.err_photo", name=name))
    if offer == "propose" and n_photos < 1:
        errors.append(t("p.err_photo_min"))
    if n_photos > images.MAX_IMAGES:
        errors.append(t("p.image_max", n=images.MAX_IMAGES))
    return errors


def _clean(data: dict) -> tuple:
    """Valeurs communes à l'insertion et à la mise à jour, dans l'ordre des colonnes."""
    return (
        data["title"].strip(), data["listing_type"], data["city"], data["quartier"].strip(),
        (data.get("address") or "").strip() or None, data.get("university") or None,
        int(data["price_mad"]), data.get("deposit_mad"), int(bool(data.get("charges_incl"))),
        data.get("surface") or None, data.get("rooms") or None,
        int(bool(data.get("furnished"))), data.get("gender_pref") or "Tous",
        json.dumps([a for a in db.AMENITIES if a in (data.get("amenities") or [])]),
        data.get("available_from"), data["description"].strip(),
        (data.get("contact_phone") or "").strip() or None,
    )


# --------------------------------------------------------------------------- #
# Écriture
# --------------------------------------------------------------------------- #
def add_listing(owner_id: int, data: dict, image_files=None) -> tuple[int | None, list[str]]:
    """Publie une annonce. Retourne (id, []) ou (None, erreurs).

    Le type d'annonce découle du compte : logement pour un propriétaire validé,
    « je cherche un colocataire » pour un étudiant.
    """
    owner = _owner(owner_id)
    offer = offer_for(owner)
    if offer is None:
        raise PermissionError("account cannot publish")
    files = list(image_files or [])
    errors = validate(data, offer, len(files), images.check(files))
    if errors:
        return None, errors

    photo_names, _bad = images.save(files)
    conn = db.get_conn()
    cur = conn.execute(
        """INSERT INTO listings (owner_id, offer, title, listing_type, city, quartier, address,
                                 university, price_mad, deposit_mad, charges_incl, surface, rooms,
                                 furnished, gender_pref, amenities, available_from, description,
                                 contact_phone, images, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (owner_id, offer, *_clean(data), json.dumps(photo_names), db.now()),
    )
    conn.commit()
    _set_featured(cur.lastrowid, owner, data)
    return cur.lastrowid, []


def update_listing(listing_id: int, owner_id: int, data: dict, keep_images: list[str],
                   new_files=None) -> list[str]:
    """Modifie une annonce de son propriétaire. Retourne la liste des erreurs (vide si OK)."""
    current = get_listing(listing_id, include_inactive=True)
    if not current or current["owner_id"] != owner_id:
        raise PermissionError("not the owner")
    keep = [n for n in current["images"] if n in set(keep_images)]
    files = list(new_files or [])
    # Les anciennes annonces sans photo téléversée gardent leur photo externe (image_url)
    n_photos = len(keep) + len(files) + (1 if current.get("image_url") else 0)
    errors = validate(data, current["offer"], n_photos, images.check(files),
                      current_type=current["listing_type"], current_city=current["city"])
    if errors:
        return errors

    added, _bad = images.save(files)
    conn = db.get_conn()
    conn.execute(
        """UPDATE listings SET title=?, listing_type=?, city=?, quartier=?, address=?,
                               university=?, price_mad=?, deposit_mad=?, charges_incl=?,
                               surface=?, rooms=?, furnished=?, gender_pref=?, amenities=?,
                               available_from=?, description=?, contact_phone=?, images=?
           WHERE id = ? AND owner_id = ?""",
        (*_clean(data), json.dumps(keep + added), listing_id, owner_id),
    )
    conn.commit()
    _set_featured(listing_id, _owner(owner_id), data)
    images.delete([n for n in current["images"] if n not in keep])
    return []


def update_status(listing_id: int, owner_id: int, status: str) -> bool:
    """Disponible <-> louée. Une annonce retirée par la modération ne peut pas être
    remise en ligne par son propriétaire."""
    if status not in ("active", "loue"):
        return False
    conn = db.get_conn()
    cur = conn.execute(
        "UPDATE listings SET status = ? WHERE id = ? AND owner_id = ? "
        "AND status IN ('active', 'loue')",
        (status, listing_id, owner_id),
    )
    conn.commit()
    return cur.rowcount > 0


def delete_listing(listing_id: int, owner_id: int) -> None:
    """Supprime une annonce pour tout le monde, mais garde sa ligne (titre, ville) pour
    que les conversations liées restent lisibles avec la mention « annonce supprimée ».
    Photos, adresse et favoris sont effacés."""
    conn = db.get_conn()
    row = conn.execute(
        "SELECT * FROM listings WHERE id = ? AND owner_id = ? AND status != 'supprime'",
        (listing_id, owner_id),
    ).fetchone()
    if row:
        images.delete(_decode(row)["images"])
        conn.execute(
            """UPDATE listings SET status = 'supprime', images = '[]', image_url = NULL,
                                   address = NULL, contact_phone = NULL
               WHERE id = ? AND owner_id = ?""",
            (listing_id, owner_id),
        )
        conn.execute("DELETE FROM favorites WHERE listing_id = ?", (listing_id,))
        conn.commit()


def my_listings(owner_id: int) -> list[dict]:
    rows = db.get_conn().execute(
        _base_query() + " WHERE l.owner_id = ? AND l.status != 'supprime' "
        "ORDER BY l.created_at DESC", (owner_id,)
    ).fetchall()
    return [_decode(r) for r in rows]


def increment_views(listing_id: int) -> None:
    conn = db.get_conn()
    conn.execute("UPDATE listings SET views = views + 1 WHERE id = ?", (listing_id,))
    conn.commit()


# --------------------------------------------------------------------------- #
# Favoris
# --------------------------------------------------------------------------- #
def is_favorite(user_id: int, listing_id: int) -> bool:
    return db.get_conn().execute(
        "SELECT 1 FROM favorites WHERE user_id = ? AND listing_id = ?", (user_id, listing_id)
    ).fetchone() is not None


def toggle_favorite(user_id: int, listing_id: int) -> bool:
    """Retourne True si l'annonce est maintenant en favori."""
    conn = db.get_conn()
    if is_favorite(user_id, listing_id):
        conn.execute("DELETE FROM favorites WHERE user_id = ? AND listing_id = ?",
                     (user_id, listing_id))
        saved = False
    else:
        conn.execute("INSERT OR IGNORE INTO favorites (user_id, listing_id, created_at) VALUES (?,?,?)",
                     (user_id, listing_id, db.now()))
        saved = True
    conn.commit()
    return saved


def my_favorites(user_id: int) -> list[dict]:
    rows = db.get_conn().execute(
        _base_query() + " JOIN favorites f ON f.listing_id = l.id WHERE f.user_id = ? "
        "AND l.status != 'supprime' ORDER BY f.created_at DESC",
        (user_id,),
    ).fetchall()
    return [_decode(r) for r in rows]


# --------------------------------------------------------------------------- #
# Affichage
# --------------------------------------------------------------------------- #
def rel_days(iso: str | None) -> int:
    if not iso:
        return 0
    try:
        return max(0, (datetime.now() - datetime.fromisoformat(iso)).days)
    except ValueError:
        return 0


def rel_time(iso: str | None) -> str:
    days = rel_days(iso)
    if st.session_state.get("lang") == "ary":
        if days == 0:
            return "اليوم"
        if days == 1:
            return "البارح"
        if days < 30:
            return f"منذ {days} يوم"
        return f"منذ {days // 30} شهر"
    if days == 0:
        return "aujourd'hui"
    if days == 1:
        return "hier"
    if days < 30:
        return f"il y a {days} jours"
    return f"il y a {days // 30} mois"


def fmt_mad(value: float | int) -> str:
    return f"{value:,.0f}".replace(",", " ") + " DH"
