"""Profil — informations, vérification du statut étudiant, annonces et favoris."""

import html

import streamlit as st

from core import ads, auth
from core import db
from core import documents as D
from core import listings as L
from core import messaging as M
from core import premium
from core import reports as R
from core import ui
from core.db import CITIES, UNIVERSITIES
from core.i18n import t

st.title(f"👤 {t('pr.title')}")
ads.show("banner", 0)

user = auth.current_user()
if user is None:
    st.warning(t("m.need_login"))
    if st.button(t("a.login_t"), type="primary"):
        ui.goto("views/account.py")
    st.stop()

ui.render(
    f"""
    <div class="k-card" style="box-shadow:none;background:#fdfaf4">
        <div class="k-top">
            <div><b style="font-size:1.15rem">👤 {html.escape(user['full_name'])}</b><br>
                 <span class="k-mini">✉️ {html.escape(user['email'])}</span></div>
            <div>{ui.owner_badge(user['is_verified'], user.get('account_type'))}
                 {ui.premium_badge() if premium.is_premium(user) else ''}</div>
        </div>
    </div>
    """
)
st.write("")

# --------------------------------------------------------------------------- #
# Statut de validation du compte + justificatifs
# --------------------------------------------------------------------------- #
account_type = user.get("account_type") or "etudiant"
status = user.get("status") or "en_attente"
missing = D.missing_slots(user)

if status == "valide":
    ui.alert(t("v.ok"), kind="ok")
elif status == "refuse":
    ui.alert(t("v.refused", reason=html.escape(user.get("rejection_reason") or "—")))
elif missing:
    ui.alert(t("v.missing"))
else:
    ui.alert(t("v.pending_review"), kind="info")
if status != "valide" and account_type == "proprietaire":
    st.caption(t("v.owner_cannot_publish"))

my_docs = D.list_for(user["id"])
if my_docs:
    with st.expander(f"📎 {t('d.mine')} ({len(my_docs)})"):
        for d in my_docs:
            kind_label = t("d.kind." + d["kind"])
            name = html.escape(d["original_name"] or "")
            st.markdown(f"- **{kind_label}** — {name} · {d['uploaded_at'][:10]}")
        st.caption(t("d.private"))

if status != "valide":
    st.markdown(f"**{t('d.resubmit_t')}**")
    slots = list(D.SLOTS.get(account_type, {}))
    # Hors du formulaire : le choix de l'emplacement met à jour les types proposés
    slot = st.selectbox(t("d.which"), slots,
                        index=slots.index(missing[0]) if missing else 0, key="rs_slot",
                        format_func=lambda s: t(f"d.slot.{s}")
                        + (f"  ⚠️ {t('d.missing_tag')}" if s in missing else ""))
    with st.form("resubmit_form"):
        kind, uploaded = ui.document_input(account_type, slot, key=f"rs_{slot}")
        sent = st.form_submit_button(t("d.send"), type="primary")
    if sent:
        try:
            D.resubmit(user["id"], slot, kind, uploaded)
        except D.DocumentError as e:
            st.error(t(e.key, name=e.name))
        else:
            ui.flash(t("d.sent"))
            st.rerun()

# --------------------------------------------------------------------------- #
# Premium (abonnement simulé)
# --------------------------------------------------------------------------- #
ui.section(f"⭐ {t('pm.section')}", hint=t("pm.banner"))
current_plan = premium.plan_of(user)
if current_plan:
    ui.alert(t("pm.profile_active", plan=t("pm.plan." + current_plan),
               since=(user.get("premium_since") or "")[:10]), kind="ok")
    other = next(p for p in premium.TIERS if p != current_plan)
    c1, c2, _ = st.columns([1.3, 1, 1.2])
    with c1:       # changer d'offre : ouvre le paiement simulé de l'autre offre
        if st.button(t("pm.switch_to", plan=t("pm.plan." + other)), key="pm_switch", type="primary",
                     use_container_width=True):
            st.session_state["pm_checkout"] = other
            ui.goto("views/premium.py")
    with c2:
        if st.button(f"✖ {t('pm.cancel')}", key="pm_cancel", use_container_width=True):
            premium.cancel(user)
            ui.flash(t("pm.cancelled"))
            st.rerun()
else:
    st.caption(t("pm.profile_free"))
    if st.button(f"⭐ {t('pm.go')}", key="pm_profile_go", type="primary"):
        ui.goto("views/premium.py")

# --------------------------------------------------------------------------- #
# Informations
# --------------------------------------------------------------------------- #
ui.section(t("pr.my"))
with st.form("profile_form"):
    c1, c2 = st.columns(2)
    with c1:
        # Anciens comptes : prénom / nom déduits du nom complet
        first_default, _, last_default = user["full_name"].partition(" ")
        first_name = st.text_input(t("a.first_name"),
                                   value=user.get("first_name") or first_default, key="pf_first")
        last_name = st.text_input(t("a.last_name"),
                                  value=user.get("last_name") or last_default, key="pf_last")
        phone = st.text_input(t("a.phone"), value=user.get("phone") or "", key="pf_phone")
        if user.get("account_type") == "etudiant":
            university = st.selectbox(
                t("a.university"), UNIVERSITIES,
                index=UNIVERSITIES.index(user["university"]) if user.get("university") in UNIVERSITIES
                else len(UNIVERSITIES) - 1,
                key="pf_uni",
            )
        else:
            university = user.get("university")
    with c2:
        city = st.selectbox(
            t("a.city"), CITIES,
            index=CITIES.index(user["city"]) if user.get("city") in CITIES else 0, key="pf_city",
        )
        bio = st.text_area(t("pr.bio"), value=user.get("bio") or "", key="pf_bio",
                           placeholder=t("pr.bio_ph"), height=100)
    saved = st.form_submit_button(t("pr.save"), type="primary", use_container_width=True)

if saved:
    first_name, last_name = first_name.strip(), last_name.strip()
    if len(first_name) < 2 or len(last_name) < 2:
        st.error(t("a.err_first") if len(first_name) < 2 else t("a.err_last"))
    elif not auth.valid_phone(phone):
        st.error(t("a.err_phone"))
    else:
        conn = db.get_conn()
        if user.get("account_type") == "proprietaire":
            uni = user.get("university")
        else:
            uni = university
        conn.execute(
            """UPDATE users SET full_name=?, first_name=?, last_name=?, phone=?, university=?,
                                city=?, bio=? WHERE id=?""",
            (f"{first_name} {last_name}", first_name, last_name, auth.normalize_phone(phone),
             uni, city, bio.strip(), user["id"]),
        )
        conn.commit()
        ui.flash(t("pr.saved"))
        st.rerun()

# --------------------------------------------------------------------------- #
# Statistiques + onglets
# --------------------------------------------------------------------------- #
my_listings = L.my_listings(user["id"])
favorites = L.my_favorites(user["id"])
my_reports = R.my_reports(user["id"])

ui.section(t("pr.stats"))
ui.stat_tiles({
    t("pr.listings"): len(my_listings),
    t("pr.messages"): len(M.list_conversations(user["id"])),
    t("pr.favorites"): len(favorites),
    t("pr.reports"): len(my_reports),
})

st.write("")
tab1, tab2, tab3 = st.tabs([
    f"🏠 {t('pr.listings')} ({len(my_listings)})",
    f"❤️ {t('pr.favorites')} ({len(favorites)})",
    f"🚨 {t('pr.reports')} ({len(my_reports)})",
])

with tab1:
    # La gestion (modifier, louée, supprimer) se fait sur la page « Mes annonces »
    if st.button(f"🗂 {t('ml.title')}", type="primary"):
        ui.goto("views/my_listings.py")
    if not my_listings:
        st.info(t("p.none_yet"))
    for l in my_listings:
        ui.render(ui.listing_card(l))
        st.write("")

with tab2:
    if not favorites:
        st.info(t("pr.fav_none"))
        if st.button(f"🔍 {t('home.cta')}"):
            ui.goto("views/listings.py")
    for l in favorites:
        ui.render(ui.listing_card(l))
        bc1, bc2 = st.columns([1.4, 1])
        with bc1:
            if st.button(f"👁 {t('l.details')}", key=f"favd_{l['id']}", use_container_width=True):
                ui.open_listing(l["id"])
        with bc2:
            if st.button(f"💔 {t('p.delete')}", key=f"unfav_{l['id']}", use_container_width=True):
                L.toggle_favorite(user["id"], l["id"])
                st.rerun()
        st.write("")

with tab3:
    if not my_reports:
        st.info(t("pr.none"))
    for r in my_reports:
        status = t("pr.report_done") if r["status"] != "ouvert" else t("pr.report_open")
        pill = '<span class="k-pill ok">' if r["status"] != "ouvert" else '<span class="k-pill warn">'
        ui.render(
            f"""
            <div class="k-card" style="box-shadow:none;padding:.8rem 1rem">
                <div class="k-top">
                    <div><b>🏠 {html.escape(r['listing_title'])}</b>
                         <span class="k-mini"> — {html.escape(r['listing_city'])}</span><br>
                         <span class="k-mini">🚩 {html.escape(r['reason'])}</span></div>
                    <div>{pill}{status}</span></div>
                </div>
                {('<div class="k-mini" style="margin-top:.35rem">' + html.escape(r['details']) + '</div>') if r.get('details') else ''}
            </div>
            """
        )
        st.write("")

st.write("")
ui.section(t("pr.danger"))
ui.alert(t("pr.delete_warn"))
if st.button(t("pr.delete_account")):
    auth.delete_account(user["id"])
    ui.flash("👋")
    ui.goto("views/home.py")
