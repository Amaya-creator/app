"""Annonces d'exemple à Agadir (quartiers proches des établissements universitaires).

Tout ce qui est créé ici est marqué `is_sample = 1` (comptes et annonces) : on peut donc
tout retirer sans toucher aux vrais comptes ni aux vraies annonces.

    python -m core.sample_data add      # ajoute comptes, 8 annonces avec photos et des avis
    python -m core.sample_data add-reviews  # ajoute seulement les avis (annonces déjà en place)
    python -m core.sample_data remove   # supprime uniquement ce qui est marqué « exemple »
    python -m core.sample_data status   # compte les éléments d'exemple présents

Les photos viennent de `assets/sample_listings/` (Unsplash, usage libre).
"""

from __future__ import annotations

import json
import secrets
import sys
from datetime import date, timedelta
from pathlib import Path

from . import db, images

PHOTO_DIR = db.BASE_DIR / "assets" / "sample_listings"

U_UIZ = db.U_UIZ
U_ENCG = db.U_ENCG_AG
U_ENSA = "ENSA Agadir"
U_FSJES = "FSJES Agadir"
U_FS = "Faculté des Sciences Agadir"

# --------------------------------------------------------------------------- #
# Comptes fictifs (mot de passe aléatoire : on ne se connecte pas avec)
# --------------------------------------------------------------------------- #
SAMPLE_USERS = [
    # (clé, nom, email, type, université, téléphone, bio)
    ("rachid", "Rachid Amellal", "exemple.rachid@edudar-exemple.test", "proprietaire", None,
     "0600-000101", "Propriétaire à Agadir, je loue en direct à des étudiants (compte d'exemple)."),
    ("latifa", "Latifa Ouhssaine", "exemple.latifa@edudar-exemple.test", "proprietaire", None,
     "0600-000102", "Propriétaire de plusieurs logements étudiants à Agadir (compte d'exemple)."),
    ("yassine", "Yassine Aït Brahim", "exemple.yassine@edudar-exemple.test", "etudiant", U_FS,
     "0600-000103", "Étudiant en licence à la Faculté des Sciences d'Agadir (compte d'exemple)."),
]

# --------------------------------------------------------------------------- #
# Annonces. Distances estimées d'après les positions OpenStreetMap des
# établissements et des quartiers (à pied ≈ 80 m/min).
# --------------------------------------------------------------------------- #
SAMPLE_LISTINGS = [
    dict(
        owner="latifa", title="Chambre simple près de la Faculté des Sciences", type="Chambre",
        offer="propose", quartier="Al Houda", address="Rue de la Fac, Al Houda (adresse d'exemple)",
        university=U_FS, price=900, deposit=900, charges=False, surface=12, rooms=1, furnished=True,
        gender="Filles", days_from_now=10, age=3, views=84,
        amenities=["wifi", "eau_chaude"],
        description="Petite chambre meublée (lit, bureau, armoire) dans un appartement calme, à 7 minutes "
                    "à pied de la Faculté des Sciences. Wifi et eau chaude inclus, électricité en sus. "
                    "Cuisine partagée avec 2 étudiantes.",
        photos=["L2_1", "L2_2", "L2_3"],
    ),
    dict(
        owner="rachid", title="Chambre meublée à Hay Salam, à côté de l'ENCG", type="Chambre",
        offer="propose", quartier="Hay Salam", address="Avenue Massoude Al Wafqaoui, Hay Salam (adresse d'exemple)",
        university=U_ENCG, price=1100, deposit=1100, charges=True, surface=14, rooms=1, furnished=True,
        gender="Tous", days_from_now=5, age=6, views=121,
        amenities=["wifi", "eau_chaude", "cuisine"],
        description="Chambre meublée et lumineuse dans un appartement partagé, à 6 minutes à pied de l'ENCG "
                    "Agadir. Charges, wifi et eau chaude compris. Cuisine équipée, commerces et cafés à côté.",
        photos=["L1_1", "L1_2", "L1_3"],
    ),
    dict(
        owner="latifa", title="Chambre en colocation mixte - Tilila", type="Colocation",
        offer="propose", quartier="Tilila", address="Rue 8, Tilila (adresse d'exemple)",
        university=U_FSJES, price=1000, deposit=1000, charges=True, surface=15, rooms=1, furnished=True,
        gender="Tous", days_from_now=20, age=9, views=57,
        amenities=["wifi", "eau_chaude", "cuisine", "machine_laver"],
        description="Chambre dans une colocation de 3 étudiants, à environ 3 km de la FSJES (10 minutes en bus "
                    "ou en petit taxi). Loyer tout compris, cuisine équipée, machine à laver. Ambiance calme.",
        photos=["L4_1", "L4_2", "L4_3"],
    ),
    dict(
        owner="yassine", title="Je cherche un colocataire - appartement à Al Houda", type="Colocation",
        offer="cherche", quartier="Al Houda", address="Près de la Faculté des Sciences, Al Houda (adresse d'exemple)",
        university=U_FS, price=1200, deposit=1200, charges=False, surface=65, rooms=3, furnished=True,
        gender="Garçons", days_from_now=15, age=2, views=36,
        amenities=["wifi", "eau_chaude", "cuisine"],
        description="Étudiant en licence à la Faculté des Sciences, je cherche un colocataire sérieux pour "
                    "partager un appartement de 3 chambres, à 7 minutes à pied de la fac. Loyer : 1200 DH par "
                    "personne, charges en sus (environ 150 DH).",
        photos=["L5_1", "L5_2"],
    ),
    dict(
        owner="rachid", title="Studio meublé à Hay Dakhla, 10 min de l'ENCG", type="Studio",
        offer="propose", quartier="Dakhla", address="Rue 15, Hay Dakhla (adresse d'exemple)",
        university=U_ENCG, price=2200, deposit=2200, charges=True, surface=28, rooms=1, furnished=True,
        gender="Tous", days_from_now=12, age=4, views=143,
        amenities=["wifi", "eau_chaude", "cuisine", "climatisation"],
        description="Studio meublé avec coin cuisine et salle de douche privée, à 10 minutes à pied de l'ENCG "
                    "Agadir et à 15 minutes de la Faculté des Sciences. Climatisation, wifi et charges inclus. "
                    "Entrée indépendante.",
        photos=["L3_1", "L3_2", "L3_3"],
    ),
    dict(
        owner="rachid", title="Studio indépendant à Founty, près du campus", type="Studio",
        offer="propose", quartier="Founty", address="Rue Al Koronful, Haut Founty (adresse d'exemple)",
        university=U_UIZ, price=2400, deposit=2400, charges=True, surface=30, rooms=1, furnished=True,
        gender="Tous", days_from_now=30, age=7, views=98,
        amenities=["wifi", "eau_chaude", "cuisine", "climatisation"],
        description="Studio récent et calme, à 8 minutes à pied de la présidence de l'Université Ibn Zohr. "
                    "Meublé, cuisine équipée, climatisation. Wifi et eau inclus, électricité à part. "
                    "Quartier résidentiel sûr.",
        photos=["L6_1", "L6_2"],
    ),
    dict(
        owner="latifa", title="Appartement 3 chambres à Tilila - idéal 3 étudiants", type="Appartement",
        offer="propose", quartier="Tilila", address="Avenue principale, Tilila (adresse d'exemple)",
        university=U_FSJES, price=3500, deposit=3500, charges=False, surface=80, rooms=3, furnished=False,
        gender="Tous", days_from_now=40, age=11, views=72,
        amenities=["eau_chaude", "cuisine"],
        description="Appartement de 3 chambres avec grand salon, non meublé, à environ 3 km de la FSJES (10 "
                    "minutes en voiture ou en bus). Chaque étudiant paie environ 1170 DH. Charges en sus. "
                    "Propriétaire flexible sur la durée du bail.",
        photos=["L7_1", "L7_2", "L7_3"],
    ),
    dict(
        owner="rachid", title="Appartement 3 chambres meublé à Founty, proche ENSA", type="Appartement",
        offer="propose", quartier="Founty", address="Quartier Haut Founty (adresse d'exemple)",
        university=U_ENSA, price=4500, deposit=4500, charges=True, surface=95, rooms=3, furnished=True,
        gender="Tous", days_from_now=25, age=1, views=39,
        amenities=["wifi", "eau_chaude", "cuisine", "machine_laver", "climatisation"],
        description="Grand appartement meublé et rénové, à 10 minutes à pied de l'ENSA Agadir et du campus de "
                    "l'Université Ibn Zohr. Wifi, climatisation et machine à laver. Charges comprises, "
                    "résidence sécurisée avec gardien.",
        photos=["L8_1", "L8_2", "L8_3"],
    ),
]


# --------------------------------------------------------------------------- #
# Avis d'exemple : étudiants fictifs (chacun a une conversation avec le propriétaire)
# --------------------------------------------------------------------------- #
SAMPLE_REVIEWERS = [
    # (clé, nom, email, université, téléphone)
    ("hind", "Hind Rahmouni", "exemple.hind@edudar-exemple.test", U_ENCG, "0600-000201"),
    ("omar", "Omar Belkadi", "exemple.omar@edudar-exemple.test", U_FS, "0600-000202"),
    ("sara", "Sara Lahlou", "exemple.sara@edudar-exemple.test", U_FSJES, "0600-000203"),
    ("amine", "Amine Tahiri", "exemple.amine@edudar-exemple.test", U_ENSA, "0600-000204"),
]

SAMPLE_REVIEWS = [
    # (index dans SAMPLE_LISTINGS, étudiant, (propreté, qualité/prix, proximité, sérieux),
    #  commentaire, âge en jours, réponse du propriétaire, statut)
    (1, "hind", (5, 4, 5, 5), "Chambre propre et bien meublée, le propriétaire est très réactif. "
     "L'ENCG est vraiment à côté.", 20, "Merci Hind, bonne continuation dans vos études !", "visible"),
    (1, "omar", (4, 5, 4, 4), "Très bon rapport qualité/prix pour le quartier.", 9, None, "visible"),
    (1, "sara", (3, 3, 4, 4), "Correct dans l'ensemble, mais un peu de bruit le soir.", 3, None, "visible"),
    (0, "omar", (3, 5, 5, 3), "Pas cher et à deux pas de la fac. La chambre est simple, "
     "mais on a tout ce qu'il faut pour étudier.", 15,
     "Merci pour votre retour, je vais refaire la peinture cet été.", "visible"),
    (0, "amine", (2, 4, 5, 2), "Propreté moyenne à mon arrivée et le propriétaire a mis du temps "
     "à répondre.", 6, None, "visible"),
    (2, "sara", (4, 5, 2, 4), "Loyer très correct, mais c'est loin de la FSJES : il faut prendre "
     "le bus tous les jours.", 12, None, "visible"),
    (2, "hind", (5, 5, 3, 5), "Colocation sympa et propriétaire sérieuse, tout est comme dans "
     "l'annonce.", 4, "Avec plaisir, merci Hind !", "visible"),
    (4, "hind", (5, 4, 5, 5), "Studio impeccable, la climatisation est un vrai plus. L'ENCG est "
     "à 10 minutes à pied.", 25, "Merci, ravi que le studio vous ait plu.", "visible"),
    (4, "amine", (4, 3, 5, 4), "Un peu cher mais très propre, et bien situé.", 8, None, "visible"),
    (4, "omar", (1, 2, 4, 1), "Propriétaire malhonnête, à fuir absolument !!!", 2, None, "masque"),
    (5, "sara", (5, 4, 4, 5), "Quartier calme et studio récent, idéal pour réviser.", 14, None, "visible"),
    (6, "omar", (3, 4, 2, 3), "Grand appartement mais non meublé, et loin de la fac.", 18, None, "visible"),
    (7, "amine", (5, 4, 5, 5), "Très bel appartement, proche de l'ENSA. Le propriétaire a "
     "répondu à toutes mes questions.", 5, "Merci Amine, bonne année universitaire !", "visible"),
    (7, "hind", (4, 3, 5, 4), "Spacieux et bien équipé, le loyer reste élevé pour un étudiant.", 2,
     None, "visible"),
]

SAMPLE_REVIEW_REPORTS = [
    # (position dans SAMPLE_REVIEWS, signalé par (clé propriétaire), motif, statut)
    (9, "rachid", "rv.r.abusif", "traite"),      # avis masqué
    (4, "latifa", "rv.r.faux", "ouvert"),        # signalement à examiner dans l'administration
]


class _Upload:
    """Fichier minimal compatible avec images._thumb (méthode getvalue)."""

    def __init__(self, data: bytes):
        self._data = data

    def getvalue(self) -> bytes:
        return self._data


def _store_photo(key: str) -> str:
    """Copie une photo d'exemple dans data/images/ (avec miniature). Retourne son nom."""
    data = (PHOTO_DIR / f"{key}.jpg").read_bytes()
    images.IMG_DIR.mkdir(parents=True, exist_ok=True)
    name = secrets.token_hex(8) + ".jpg"
    (images.IMG_DIR / name).write_bytes(data)
    (images.IMG_DIR / ("thumb_" + name)).write_bytes(images._thumb(_Upload(data)))
    return name


def _conn():
    conn = db.connect()
    conn.executescript(db.SCHEMA)
    db._migrate(conn)           # ajoute la colonne is_sample à une base existante
    return conn


def add() -> str:
    conn = _conn()
    if conn.execute("SELECT COUNT(*) FROM listings WHERE is_sample = 1").fetchone()[0]:
        return "Des annonces d'exemple existent déjà : lancez d'abord « remove »."
    missing = [k for item in SAMPLE_LISTINGS for k in item["photos"] if not (PHOTO_DIR / f"{k}.jpg").exists()]
    if missing:
        return f"Photos manquantes dans {PHOTO_DIR} : {', '.join(missing)}"
    if conn.execute("SELECT 1 FROM users WHERE email IN (%s)" % ",".join("?" * len(SAMPLE_USERS)),
                    [u[2] for u in SAMPLE_USERS]).fetchone():
        return "Un compte d'exemple existe déjà sans être marqué : abandon."

    ids = {}
    for key, name, email, acc_type, uni, phone, bio in SAMPLE_USERS:
        first, _, last = name.partition(" ")
        cur = conn.execute(
            """INSERT INTO users (full_name, first_name, last_name, email, password_hash, phone,
                                  university, city, bio, account_type, status, is_verified,
                                  is_sample, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (name, first, last, email, db.hash_password(secrets.token_urlsafe(24)), phone, uni,
             "Agadir", bio, acc_type, "valide", 1, 1, db._days_ago(30)),
        )
        ids[key] = cur.lastrowid

    phones = {u[0]: u[5] for u in SAMPLE_USERS}
    for item in SAMPLE_LISTINGS:
        photos = [_store_photo(k) for k in item["photos"]]
        conn.execute(
            """INSERT INTO listings (owner_id, offer, title, listing_type, city, quartier, address,
                                     university, price_mad, deposit_mad, charges_incl, surface, rooms,
                                     furnished, gender_pref, amenities, available_from, description,
                                     contact_phone, images, views, is_sample, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ids[item["owner"]], item["offer"], item["title"], item["type"], "Agadir", item["quartier"],
             item["address"], item["university"], item["price"], item["deposit"], int(item["charges"]),
             item["surface"], item["rooms"], int(item["furnished"]), item["gender"],
             json.dumps(item["amenities"]),
             str(date.today() + timedelta(days=item["days_from_now"])), item["description"],
             phones[item["owner"]], json.dumps(photos), item["views"], 1, db._days_ago(item["age"])),
        )
    conn.commit()
    return (f"{len(SAMPLE_USERS)} comptes et {len(SAMPLE_LISTINGS)} annonces d'exemple ajoutés. "
            + add_reviews())


def add_reviews() -> str:
    """Avis d'exemple sur les annonces d'exemple (comptes étudiants, conversations, avis)."""
    conn = _conn()
    owner_ids = {}
    for key, _name, email, *_rest in SAMPLE_USERS:
        row = conn.execute("SELECT id FROM users WHERE email = ? AND is_sample = 1", (email,)).fetchone()
        owner_ids[key] = row["id"] if row else None
    listing_ids = []
    for item in SAMPLE_LISTINGS:
        row = conn.execute("SELECT id FROM listings WHERE title = ? AND is_sample = 1",
                           (item["title"],)).fetchone()
        listing_ids.append(row["id"] if row else None)
    if None in listing_ids or None in owner_ids.values():
        return "Avis non ajoutés : les annonces d'exemple sont absentes (lancez « add » d'abord)."
    if conn.execute("SELECT COUNT(*) FROM reviews WHERE is_sample = 1").fetchone()[0]:
        return "Des avis d'exemple existent déjà."
    if conn.execute("SELECT 1 FROM users WHERE email IN (%s)" % ",".join("?" * len(SAMPLE_REVIEWERS)),
                    [r[2] for r in SAMPLE_REVIEWERS]).fetchone():
        return "Un compte étudiant d'exemple existe déjà sans être marqué : abandon."

    students = {}
    for key, name, email, uni, phone in SAMPLE_REVIEWERS:
        first, _, last = name.partition(" ")
        cur = conn.execute(
            """INSERT INTO users (full_name, first_name, last_name, email, password_hash, phone,
                                  university, city, bio, account_type, status, is_verified,
                                  is_sample, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (name, first, last, email, db.hash_password(secrets.token_urlsafe(24)), phone, uni,
             "Agadir", "Étudiant(e) d'exemple (compte de démonstration).", "etudiant", "valide", 1, 1,
             db._days_ago(60)),
        )
        students[key] = cur.lastrowid

    review_ids = []
    for idx, who, ratings, comment, age, reply, status in SAMPLE_REVIEWS:
        listing_id, student_id = listing_ids[idx], students[who]
        item = SAMPLE_LISTINGS[idx]
        owner_id = owner_ids[item["owner"]]
        # La règle d'éligibilité exige une conversation où le propriétaire a répondu
        u1, u2 = sorted([student_id, owner_id])
        conv = conn.execute(
            "INSERT INTO conversations (listing_id, user1_id, user2_id, created_at) VALUES (?,?,?,?)",
            (listing_id, u1, u2, db._days_ago(age + 4)),
        ).lastrowid
        conn.execute(
            "INSERT INTO messages (conversation_id, sender_id, body, is_read, created_at) VALUES (?,?,?,1,?)",
            (conv, student_id, f"Bonjour, « {item['title']} » est-il toujours disponible ?",
             db._days_ago(age + 4)))
        conn.execute(
            "INSERT INTO messages (conversation_id, sender_id, body, is_read, created_at) VALUES (?,?,?,1,?)",
            (conv, owner_id, "Bonjour, oui. Vous pouvez passer le visiter cette semaine.",
             db._days_ago(age + 3)))
        cur = conn.execute(
            """INSERT INTO reviews (listing_id, author_id, r_cleanliness, r_value, r_proximity, r_owner,
                                    comment, status, owner_reply, owner_reply_at, is_sample, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (listing_id, student_id, *ratings, comment, status, reply,
             db._days_ago(max(age - 1, 0)) if reply else None, 1, db._days_ago(age)),
        )
        review_ids.append(cur.lastrowid)

    for position, reporter, reason, report_status in SAMPLE_REVIEW_REPORTS:
        conn.execute(
            "INSERT INTO review_reports (review_id, reporter_id, reason, status, created_at) "
            "VALUES (?,?,?,?,?)",
            (review_ids[position], owner_ids[reporter], reason, report_status, db._days_ago(1)))
    conn.commit()
    return f"{len(SAMPLE_REVIEWERS)} étudiants et {len(SAMPLE_REVIEWS)} avis d'exemple ajoutés."


def remove() -> str:
    conn = _conn()
    names = []
    for row in conn.execute("SELECT images FROM listings WHERE is_sample = 1"):
        names += json.loads(row["images"] or "[]")
    # Les avis, signalements d'avis et conversations partent avec leurs annonces et comptes (cascade)
    n_rev = conn.execute("SELECT COUNT(*) FROM reviews WHERE is_sample = 1").fetchone()[0]
    n_list = conn.execute("DELETE FROM listings WHERE is_sample = 1").rowcount
    n_users = conn.execute("DELETE FROM users WHERE is_sample = 1").rowcount
    conn.commit()
    images.delete(names)
    return (f"{n_list} annonces, {n_rev} avis et {n_users} comptes d'exemple supprimés "
            f"({len(names)} photos).")


def status() -> str:
    conn = _conn()
    n_list = conn.execute("SELECT COUNT(*) FROM listings WHERE is_sample = 1").fetchone()[0]
    n_users = conn.execute("SELECT COUNT(*) FROM users WHERE is_sample = 1").fetchone()[0]
    n_rev = conn.execute("SELECT COUNT(*) FROM reviews WHERE is_sample = 1").fetchone()[0]
    return f"{n_list} annonces, {n_rev} avis et {n_users} comptes d'exemple présents."


if __name__ == "__main__":
    actions = {"add": add, "add-reviews": add_reviews, "remove": remove, "status": status}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        sys.exit("Usage : python -m core.sample_data [add|add-reviews|remove|status]")
    print(actions[sys.argv[1]]())
