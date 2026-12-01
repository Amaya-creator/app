"""Formulaire d'annonce partagé entre la publication et la modification."""

from __future__ import annotations

from datetime import date

import streamlit as st

from . import images as IMG
from .db import AMENITIES, CITIES, GENDER_PREFS, LISTING_TYPES, QUARTIERS, UNIVERSITIES
from .i18n import t


def _index(options: list, value, default: int = 0) -> int:
    return options.index(value) if value in options else default


def render(offer: str, existing: dict | None = None, contact_phone: str = "",
           premium_owner: bool = False) -> tuple[bool, dict, list[str], list]:
    """Affiche le formulaire. Retourne (soumis, données, photos conservées, nouveaux fichiers).

    `offer` : 'propose' (logement, champs complets et 1 photo minimum) ou
    'cherche' (recherche de colocataire, adresse/caution/photos facultatives).
    `premium_owner` : débloque l'option « Mettre mon annonce en avant » (logements seulement).
    Pas de st.form : la liste des quartiers doit suivre la ville choisie.
    """
    e = existing or {}
    k = f"lf_{e.get('id', 'new')}_"   # clés distinctes par annonce modifiée
    housing = offer == "propose"
    req = " *"
    opt = f" ({t('p.optional')})"

    st.markdown(f"**{t('p.b1')}**")
    title = st.text_input(t("p.title_f") + req, value=e.get("title", ""), key=k + "title",
                          placeholder=t("p.title_ph" if housing else "p.title_ph_cherche"))
    types = LISTING_TYPES + ([e["listing_type"]] if e.get("listing_type")
                             and e["listing_type"] not in LISTING_TYPES else [])
    ltype = st.selectbox(t("l.type") + req, types, key=k + "type",
                         index=_index(types, e.get("listing_type")))

    st.write("")
    st.markdown(f"**{t('p.b2')}**")
    r1 = st.columns([1, 1, 1.6])
    with r1[0]:
        cities = CITIES + ([e["city"]] if e.get("city") and e["city"] not in CITIES else [])
        city = st.selectbox(t("l.city") + req, cities, key=k + "city",
                            index=_index(cities, e.get("city")))
    with r1[1]:
        quartiers = QUARTIERS.get(city, ["Centre"])
        if e.get("quartier") and e.get("city") == city and e["quartier"] not in quartiers:
            quartiers = quartiers + [e["quartier"]]
        quartier = st.selectbox(t("p.quartier") + req, quartiers, key=k + "quartier",
                                index=_index(quartiers, e.get("quartier")))
    with r1[2]:
        unis = [None] + UNIVERSITIES
        university = st.selectbox(t("p.university") + opt, unis, key=k + "uni",
                                  index=_index(unis, e.get("university")),
                                  format_func=lambda v: v or "—")
    address = st.text_input(t("p.address") + (req if housing else opt),
                            value=e.get("address") or "", key=k + "address",
                            placeholder=t("p.address_ph"), help=t("p.address_help"))
    st.caption(f"🔒 {t('p.address_help')}")

    r2 = st.columns(4)
    with r2[0]:
        price = st.number_input(t("p.price") + req, min_value=0, max_value=30000, step=100,
                                value=int(e.get("price_mad") or 2000), key=k + "price")
    with r2[1]:
        deposit = st.number_input(t("p.deposit") + (req if housing else opt), min_value=0,
                                  max_value=100000, step=100, key=k + "deposit",
                                  value=e.get("deposit_mad") if e else (0 if housing else None),
                                  help=t("p.deposit_help"))
    with r2[2]:
        surface = st.number_input(t("p.surface") + (req if housing else opt), min_value=1,
                                  max_value=500, step=1, value=e.get("surface"),
                                  key=k + "surface")
    with r2[3]:
        rooms = st.number_input(t("p.rooms") + (req if housing else opt), min_value=1,
                                max_value=20, step=1, value=e.get("rooms"), key=k + "rooms")

    r3 = st.columns([1, 1, 1, 1.2])
    with r3[0]:
        charges_incl = st.checkbox(t("p.charges"), value=bool(e.get("charges_incl", True)),
                                   key=k + "charges")
    with r3[1]:
        furnished = st.radio(t("p.furnished") + req, [True, False], horizontal=True,
                             key=k + "furn", index=0 if e.get("furnished", True) else 1,
                             format_func=lambda v: t("p.yes") if v else t("p.no"))
    with r3[2]:
        gender = st.selectbox(t("p.gender"), GENDER_PREFS, key=k + "gender",
                              index=_index(GENDER_PREFS, e.get("gender_pref")))
    with r3[3]:
        try:
            dispo_default = date.fromisoformat(e["available_from"]) if e.get("available_from") \
                else date.today()
        except ValueError:
            dispo_default = date.today()
        dispo = st.date_input(t("p.dispo") + req, value=dispo_default, key=k + "dispo")

    st.markdown(f"{t('p.amenities')}")
    have = set(e.get("amenities") or [])
    cols = st.columns(len(AMENITIES))
    amenities = [a for a, col in zip(AMENITIES, cols)
                 if col.checkbox(t(f"eq.{a}"), value=a in have, key=k + f"eq_{a}")]

    # Offre Plus : logements (propriétaires) ou recherches de colocataire (étudiants)
    featured = st.checkbox(f"⭐ {t('pm.feature')}", value=bool(e.get("featured")),
                           key=k + "featured", disabled=not premium_owner,
                           help=t("pm.feature_help"))
    if not premium_owner:
        st.caption(f"🔒 {t('pm.feature_locked')}")

    st.write("")
    st.markdown(f"**{t('p.b3')}**")
    description = st.text_area(t("p.desc") + req, value=e.get("description") or "",
                               key=k + "desc", height=130, placeholder=t("p.desc_ph"))
    phone = st.text_input(t("p.phone"), value=e.get("contact_phone") or contact_phone,
                          key=k + "phone")

    # --- Photos -------------------------------------------------------------
    st.write("")
    st.markdown(f"**📷 {t('p.photos', n=IMG.MAX_IMAGES)}**"
                + (req if housing else opt))
    st.caption(t("p.photos_rule_min" if housing else "p.photos_rule", n=IMG.MAX_IMAGES))

    keep: list[str] = []
    old = [n for n in e.get("images") or [] if IMG.path_of(n)]
    if old:
        st.caption(t("p.photos_current"))
        cols = st.columns(5)
        for i, name in enumerate(old):
            with cols[i % 5]:
                st.image(str(IMG.thumb_path(name)), width="stretch")
                if not st.checkbox(t("p.photo_remove"), key=k + f"rm_{name}"):
                    keep.append(name)
    elif e.get("image_url"):
        st.caption(t("p.photo_external"))

    uploads = st.file_uploader(t("p.photos_add"), type=IMG.UPLOAD_TYPES,
                               accept_multiple_files=True, key=k + "photos",
                               help=t("p.image_help"))
    if uploads:
        st.image([f for f in uploads][: IMG.MAX_IMAGES], width=120)
    total = len(keep) + len(uploads or [])
    if total > IMG.MAX_IMAGES:
        st.warning(t("p.image_max", n=IMG.MAX_IMAGES))

    st.write("")
    submitted = st.button(t("p.save_changes") if existing else t("p.submit"),
                          type="primary", use_container_width=True, key=k + "submit")
    data = {
        "title": title,
        "listing_type": ltype,
        "city": city,
        "quartier": quartier,
        "address": address,
        "university": university,
        "price_mad": int(price or 0),
        "deposit_mad": None if deposit is None else int(deposit),
        "charges_incl": charges_incl,
        "surface": int(surface) if surface else None,
        "rooms": int(rooms) if rooms else None,
        "furnished": furnished,
        "gender_pref": gender,
        "amenities": amenities,
        "featured": featured,
        "available_from": str(dispo) if dispo else None,
        "description": description,
        "contact_phone": phone,
    }
    return submitted, data, keep, list(uploads or [])


def clear(existing: dict | None = None) -> None:
    """Vide les champs du formulaire (après publication ou modification)."""
    prefix = f"lf_{(existing or {}).get('id', 'new')}_"
    for key in [k for k in st.session_state if k.startswith(prefix)]:
        del st.session_state[key]
