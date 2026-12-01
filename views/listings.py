"""Page des annonces — liste filtrable ; le détail s'ouvre sur sa propre page."""

from __future__ import annotations

import streamlit as st

from core import ads, auth
from core import listings as L
from core import ui
from core.db import GENDER_PREFS, LISTING_TYPES, QUARTIERS
from core.i18n import t

st.title(f"🔍 {t('l.title')}")
ads.show("banner", 0)
st.caption(t("l.sub"))

user = auth.current_user()

# Ancien lien interne (session) vers une annonce : redirige vers sa page
if st.session_state.get("open_listing"):
    ui.open_listing(int(st.session_state.pop("open_listing")))

# --------------------------------------------------------------------------- #
# Filtres : quartier (le service ne couvre qu'Agadir), type, loyer max ; le reste dans « Plus de filtres »
# --------------------------------------------------------------------------- #
PRICE_CAP = 8000
st.session_state.setdefault("f_price", PRICE_CAP)   # valeur initiale (le budget peut aussi la fixer)

# Arrivée depuis le calculateur de budget : « Loyer maximum » prérempli, autres filtres remis à zéro
if "_budget_rent_max" in st.session_state:
    st.session_state.update({
        "f_price": min(PRICE_CAP, int(st.session_state.pop("_budget_rent_max"))),
        "f_quartier": "", "f_type": "", "f_q": "", "f_offer": "", "f_sort": "new",
        "f_gender": "Tous", "f_furn": False, "f_charges": False,
    })
st.write("")
with st.container(border=True):
    r1 = st.columns([1, 1, 1.6])
    with r1[0]:
        quartier = st.selectbox(t("p.quartier"), [""] + QUARTIERS["Agadir"], key="f_quartier",
                                format_func=lambda v: t("l.all_quartiers") if v == "" else v)
    with r1[1]:
        ltype = st.selectbox(t("l.type"), [""] + LISTING_TYPES, key="f_type",
                             format_func=lambda v: t("l.all_types") if v == "" else v)
    with r1[2]:
        max_price = st.slider(t("l.max_price"), 0, PRICE_CAP, step=50,
                              key="f_price", help=t("l.max_price_help", n=PRICE_CAP))

    with st.expander(t("l.more_filters")):
        r2 = st.columns([2, 1.3, 1.3])
        with r2[0]:
            q = st.text_input("🔎 " + t("l.search"), key="f_q")
        with r2[1]:
            offer = st.selectbox(
                t("l.offer"), ["", "propose", "cherche"], key="f_offer",
                format_func=lambda v: {"": t("l.offer_all"), "propose": t("l.offer_propose"),
                                       "cherche": t("l.offer_cherche")}[v],
            )
        with r2[2]:
            sort = st.selectbox(
                t("l.sort"), ["new", "price_asc", "price_desc", "popular", "best"], key="f_sort",
                format_func=lambda v: {"new": t("l.sort_new"), "price_asc": t("l.sort_price_asc"),
                                       "price_desc": t("l.sort_price_desc"),
                                       "popular": t("l.sort_popular"),
                                       "best": t("l.sort_best")}[v],
            )
        r3 = st.columns(3)
        with r3[0]:
            gender = st.selectbox(t("l.gender"), GENDER_PREFS, key="f_gender")
        with r3[1]:
            furnished = st.checkbox(t("l.furnished_only"), key="f_furn")
        with r3[2]:
            charges = st.checkbox(t("l.charges"), key="f_charges")

# --------------------------------------------------------------------------- #
# Résultats
# --------------------------------------------------------------------------- #
results = L.list_listings(
    quartier=quartier or None,
    listing_type=ltype or None,
    offer=offer or None,
    max_price=max_price if max_price < PRICE_CAP else None,   # 0 = filtre actif (aucune annonce)
    gender=gender,
    furnished=furnished,
    charges=charges,
    query=q or None,
    sort=sort,
)

st.write("")
ui.section(t("l.results", n=len(results)))

# Grille : une carte « Publicité » après chaque groupe de 4 annonces (aucune pour un compte Premium)
AD_EVERY = 4
items = []
for n, l in enumerate(results, start=1):
    items.append(l)
    if n % AD_EVERY == 0 and ads.enabled(user):
        items.append(None)

if not results:
    st.info(t("l.none"))
    st.caption(t("l.none_hint"))
else:
    ad_no = 0
    for i in range(0, len(items), 3):
        row = items[i:i + 3]
        cols = st.columns(len(row))
        for col, l in zip(cols, row):
            if l is None:
                with col:
                    ads.show("card", index=2 + ad_no, user=user)
                ad_no += 1
                continue
            with col:
                ui.render(ui.listing_card(l))
                bc1, bc2 = st.columns([1.4, 1])
                with bc1:
                    if st.button(f"👁 {t('l.details')}", key=f"det_{l['id']}",
                                 use_container_width=True):
                        ui.open_listing(l["id"])
                with bc2:
                    if user is None:
                        fav_label = f"🤍 {t('l.save')}"
                        fav_on = False
                    else:
                        fav_on = L.is_favorite(user["id"], l["id"])
                        fav_label = (f"❤️ {t('l.saved')}" if fav_on else f"🤍 {t('l.save')}")
                    if st.button(fav_label, key=f"fav_{l['id']}", use_container_width=True):
                        if user is None:
                            ui.flash(t("l.login_needed"))
                            ui.goto("views/account.py")
                        else:
                            now_on = L.toggle_favorite(user["id"], l["id"])
                            ui.flash(t("l.saved") if now_on else t("p.updated"))
                            st.rerun()
