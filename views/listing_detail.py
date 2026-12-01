"""Fiche d'une annonce : photos, informations complètes, contact et signalement.

Lien partageable : la page lit l'identifiant dans l'URL (`?id=12`).
"""

from __future__ import annotations

import html

import streamlit as st

from core import ads, auth
from core import images as IMG
from core import listings as L
from core import messaging as M
from core import reports as R
from core import reviews as RV
from core import ui
from core.i18n import t

user = auth.current_user()

if st.button(f"← {t('l.back')}"):
    ui.goto("views/listings.py")

try:
    listing_id = int(st.query_params.get("id", ""))
except ValueError:
    listing_id = None
l = L.get_listing(listing_id, include_inactive=True) if listing_id else None
is_owner = bool(user and l and user["id"] == l["owner_id"])

# Annonce introuvable, ou plus en ligne (seul son propriétaire la voit encore)
if not l or (l["status"] != "active" and not is_owner):
    st.error(t("m.listing_gone"))
    st.stop()

# Une vue comptée par session, pas à chaque rechargement de la page
seen = st.session_state.setdefault("seen_listings", set())
if l["id"] not in seen and not is_owner:
    seen.add(l["id"])
    L.increment_views(l["id"])

if is_owner and l["status"] != "active":
    ui.alert(t("l.status_" + l["status"]) + " — " + t("ml.only_you"))

# --------------------------------------------------------------------------- #
# En-tête
# --------------------------------------------------------------------------- #
offer = t("l.offer_propose") if l["offer"] == "propose" else t("l.offer_cherche")
mine_badge = f'<span class="k-pill owner">{t("l.mine")}</span> ' if is_owner else ""
charges = (f'<span class="k-pill charges">💡 {t("l.charges_incl")}</span>' if l["charges_incl"]
           else f'<span class="k-pill warn">⚡ {t("l.charges_extra")}</span>')
ui.render(
    f"""
    <div style="display:flex;gap:.4rem;flex-wrap:wrap">
        {mine_badge}<span class="k-pill type">{L.TYPE_ICONS.get(l['listing_type'], '🏠')} {html.escape(l['listing_type'])}</span>
        <span class="k-pill offer">{html.escape(offer)}</span>
        <span class="k-pill furn">🛋 {t('l.furnished') if l['furnished'] else t('l.unfurnished')}</span>
        {charges}
    </div>
    <h1 style="margin:.6rem 0 .2rem;font-size:1.9rem">{html.escape(l['title'])}</h1>
    <div class="k-price" style="font-size:1.7rem">{L.fmt_mad(l['price_mad'])}<span> {t('l.per_month')}</span></div>
    """
)
loc = f"📍 {html.escape(l['city'])}" + (f" — {html.escape(l['quartier'])}" if l.get("quartier") else "")
st.markdown(f"{loc} · {t('l.posted', d=L.rel_time(l['created_at']))}")
ads.show("banner", index=0, user=user)

# --------------------------------------------------------------------------- #
# Photos : grande photo + choix parmi les miniatures
# --------------------------------------------------------------------------- #
paths = [p for p in (IMG.path_of(n) for n in l.get("images") or []) if p]
if paths:
    idx = 0
    if len(paths) > 1:
        idx = st.segmented_control(
            t("l.photos"), list(range(len(paths))), key=f"ph_{l['id']}", default=0,
            format_func=lambda i: f"📷 {i + 1}", label_visibility="collapsed",
        ) or 0
    st.image(str(paths[idx]), width="stretch")
    if len(paths) > 1:
        thumbs = [str(IMG.thumb_path(p.name)) for p in paths]
        st.image(thumbs, width=110)
elif l.get("image_url"):
    st.image(l["image_url"], width="stretch")

open_rep = R.open_reports_count(l["id"])
if open_rep:
    ui.alert(t("l.open_report", n=open_rep))

# --------------------------------------------------------------------------- #
# Informations
# --------------------------------------------------------------------------- #
st.write("")
m = st.columns(5)
m[0].metric(t("l.m_rent"), L.fmt_mad(l["price_mad"]))
m[1].metric(t("l.m_deposit"), L.fmt_mad(l["deposit_mad"]) if l.get("deposit_mad") is not None else "—")
m[2].metric(t("l.m_surface"), f"{l['surface']} m²" if l.get("surface") else "—")
m[3].metric(t("l.m_rooms"), l["rooms"] or "—")
m[4].metric(t("l.m_dispo"), l.get("available_from") or "—")

info = []
if user:
    if l.get("address"):
        info.append(f"🏠 **{t('p.address')}** : {html.escape(l['address'])}")
elif l.get("address"):
    info.append(f"🔒 {t('l.address_login')}")
if l.get("university"):
    info.append(f"🎓 **{t('p.university')}** : {html.escape(l['university'])}")
if l.get("gender_pref") and l["gender_pref"] != "Tous":
    info.append(f"👥 **{t('l.gender')}** : {html.escape(l['gender_pref'])}")
for line in info:
    st.markdown(line)

if l.get("amenities"):
    ui.render(
        '<div style="display:flex;gap:.4rem;flex-wrap:wrap;margin:.4rem 0">'
        + "".join(f'<span class="k-pill ok">✔ {t("eq." + a)}</span>' for a in l["amenities"])
        + "</div>"
    )

st.divider()
st.markdown(f"#### 💬 {t('p.desc')}")
st.write(l.get("description") or "—")
ads.show("banner", index=2, user=user)      # encart sous la description


# --------------------------------------------------------------------------- #
# Avis des étudiants (logements seulement : une recherche de colocataire ne se note pas)
# --------------------------------------------------------------------------- #
def _crit_stars(rv: dict) -> str:
    return "".join(
        f'<span class="k-mini">{t("rv.c." + key)} {ui.stars(rv[col])}</span>' for key, col in RV.CRITERIA
    )


def _review_form(rv_mine: dict | None) -> None:
    key = f"rv_{user['id']}_{l['id']}"
    with st.expander(f"✍️ {t('rv.edit' if rv_mine else 'rv.leave')}"):
        with st.form(f"{key}_form"):
            st.caption(t("rv.rate_hint"))
            ratings = {}
            for ckey, col in RV.CRITERIA:
                st.markdown(f"**{t('rv.c.' + ckey)}**")
                v = st.feedback("stars", key=f"{key}_{ckey}",
                                default=rv_mine[col] - 1 if rv_mine else None)
                ratings[ckey] = None if v is None else v + 1
            comment = st.text_area(t("rv.comment"), value=(rv_mine or {}).get("comment") or "",
                                   max_chars=RV.COMMENT_MAX, key=f"{key}_comment")
            sent = st.form_submit_button(t("rv.update" if rv_mine else "rv.submit"),
                                         type="primary", use_container_width=True)
        if sent:
            try:
                RV.save_review(user, l, ratings, comment)
            except RV.ReviewError as err:
                st.error(t(err.key))
            else:
                ui.flash(t("rv.saved"))
                st.rerun()


if l["offer"] == "propose":
    st.divider()
    st.markdown(f"#### ⭐ {t('rv.title')}")
    rstats = RV.stats(l["id"])
    if not rstats["count"]:
        st.caption(t("rv.no_reviews"))
    else:
        crit = "".join(
            f'<div><div class="k-mini">{t("rv.c." + k)}</div>{ui.stars(v)} <b>{ui.fmt_rating(v)}</b></div>'
            for k, v in rstats["criteria"].items()
        )
        ui.render(
            f"""
            <div class="k-card" style="box-shadow:none">
                <div style="display:flex;gap:2rem;flex-wrap:wrap;align-items:center">
                    <div>
                        <div style="font-size:2.3rem;font-weight:800;line-height:1">{ui.fmt_rating(rstats['avg'])}<span style="font-size:1rem;font-weight:500"> / 5</span></div>
                        <div>{ui.stars(rstats['avg'])}</div>
                        <div class="k-mini">{t('rv.overall')} · {t('rv.count', n=rstats['count'])}</div>
                    </div>
                    <div style="display:flex;gap:1.4rem;flex-wrap:wrap">{crit}</div>
                </div>
            </div>
            """
        )

    # Mon avis : formulaire (création ou modification) si je suis autorisé(e)
    if user and not is_owner:
        mine = RV.of_author(l["id"], user["id"])
        why = RV.review_error(user, l)
        if mine and mine["status"] == "masque":
            ui.alert(t("rv.hidden_own"))
        if not why:
            _review_form(mine)
        elif not mine:
            st.caption(t(why))

    for rv in RV.for_listing(l["id"]):
        is_author = bool(user and rv["author_id"] == user["id"])
        edited = f" · {t('rv.edited')}" if rv.get("updated_at") else ""
        demo = (f'<span class="k-pill demo" title="{html.escape(t("rv.sample_help"), quote=True)}">'
                f'🧪 {t("rv.sample")}</span>' if rv["is_sample"] else "")
        comment = (f'<div style="margin-top:.45rem">{html.escape(rv["comment"]).replace(chr(10), "<br>")}</div>'
                   if rv.get("comment") else "")
        reply = ""
        if rv.get("owner_reply"):
            reply = (f'<div class="k-review-reply"><b>🏠 {t("rv.reply_title")}</b> · '
                     f'<span class="k-mini">{ui.fmt_day(rv["owner_reply_at"])}</span><br>'
                     f'{html.escape(rv["owner_reply"]).replace(chr(10), "<br>")}</div>')
        with st.container(border=True):
            ui.render(
                f"""
                <div style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:center">
                    <b>{html.escape(rv['author_name'])}</b>
                    {ui.stars(RV.overall(rv))} <b>{ui.fmt_rating(RV.overall(rv))}</b>
                    <span class="k-mini">· {ui.fmt_day(rv['created_at'])}{edited}</span>
                    {demo}
                </div>
                <div class="k-mini">✉️ {t('rv.contacted')}</div>
                <div class="k-review-crit">{_crit_stars(rv)}</div>
                {comment}
                {reply}
                """
            )
            # Propriétaire : une seule réponse par avis
            if is_owner and not rv.get("owner_reply"):
                with st.expander(f"💬 {t('rv.reply')}"):
                    with st.form(f"rv_reply_{rv['id']}"):
                        text = st.text_area(t("rv.reply_ph"), max_chars=RV.COMMENT_MAX,
                                            key=f"rv_reply_text_{rv['id']}", label_visibility="collapsed",
                                            placeholder=t("rv.reply_ph"))
                        sent = st.form_submit_button(t("rv.reply_send"), use_container_width=True)
                    if sent:
                        try:
                            RV.reply(user, rv["id"], text)
                        except RV.ReviewError as err:
                            st.error(t(err.key))
                        else:
                            ui.flash(t("rv.reply_saved"))
                            st.rerun()
            # Tout autre membre connecté peut signaler l'avis
            if user and not is_author:
                with st.expander(f"🚩 {t('rv.report')}"):
                    if RV.has_reported(user["id"], rv["id"]):
                        st.caption(t("rv.report_done"))
                    else:
                        with st.form(f"rv_report_{rv['id']}"):
                            reason = st.selectbox(t("rv.report_reason"), RV.REASONS_KEYS,
                                                  format_func=lambda k: t(k))
                            sent = st.form_submit_button(t("rv.report_send"), use_container_width=True)
                        if sent:
                            try:
                                RV.report(user, rv["id"], reason)
                            except RV.ReviewError as err:
                                st.error(t(err.key))
                            else:
                                ui.flash(t("rv.report_done"))
                                st.rerun()

st.divider()
verified = ui.owner_badge(l["owner_verified"], l.get("owner_type"))
n_owner = len([x for x in L.my_listings(l["owner_id"]) if x["status"] == "active"])
phone = (f'<div class="k-mini" style="margin-top:.4rem">📞 {html.escape(l["contact_phone"])}</div>'
         if l.get("contact_phone") and user else "")
ui.render(
    f"""
    <div class="k-card" style="box-shadow:none">
        <div class="k-top">
            <div><b>👤 {html.escape(l['owner_name'])}</b> {verified}</div>
            <div class="k-mini">{t('l.owner_listings', n=n_owner)}</div>
        </div>
        <div style="margin-top:.5rem">{ui.trust_bar(L.trust_score(l, open_rep))}</div>
        {phone}
    </div>
    """
)
st.write("")

# --------------------------------------------------------------------------- #
# Contact, favoris, signalement
# --------------------------------------------------------------------------- #
if user is None:
    st.info(t("l.login_needed"))
    if st.button(t("a.login_t"), type="primary", use_container_width=True):
        ui.goto("views/account.py")
    st.stop()

if is_owner:
    st.info(t("l.own_listing"))
    if st.button(f"✏️ {t('ml.edit')}", type="primary"):
        st.session_state["edit_listing"] = l["id"]
        ui.goto("views/my_listings.py")
    st.stop()

# --- Contact : ouvre la conversation dans « Mes conversations » ----------------
existing = M.find_conversation(l["id"], user["id"])
contact_label = t("l.contact_owner" if l["offer"] == "propose" else "l.contact_author")
c1, c2 = st.columns([1.6, 1])
with c1:
    if user["account_type"] == "proprietaire":
        # Règle inchangée : seuls les étudiants validés lancent une conversation ->
        # le bouton « Contacter » est masqué pour les propriétaires
        st.caption(t(M.start_error(user, l) or "m.err_owner"))
    elif existing:
        if st.button(f"💬 {t('l.see_conversation')}", type="primary", use_container_width=True):
            st.session_state["active_conv"] = existing
            ui.goto("views/inbox.py")
    else:
        why = M.start_error(user, l)
        if st.button(f"💬 {contact_label}", type="primary", use_container_width=True,
                     disabled=why is not None):
            # La conversation n'est créée qu'au premier message envoyé
            st.session_state["compose_listing"] = l["id"]
            st.session_state.pop("active_conv", None)
            ui.goto("views/inbox.py")
        if why:
            st.caption(t(why))
        else:
            ui.info_line(t("l.contact_free"))
with c2:
    fav_on = L.is_favorite(user["id"], l["id"])
    if st.button(f"❤️ {t('l.saved')}" if fav_on else f"🤍 {t('l.save')}",
                 use_container_width=True):
        L.toggle_favorite(user["id"], l["id"])
        st.rerun()

with st.expander(f"🚨 {t('l.report')}"):
    if R.has_reported(user["id"], l["id"]):
        st.caption(t("l.report_done"))
    else:
        with st.form("report_form"):
            reason = st.selectbox(t("l.report_reason"), R.REASONS_KEYS, format_func=lambda k: t(k))
            details = st.text_area(t("l.report_details"), height=80)
            ok = st.form_submit_button(t("l.report_send"), use_container_width=True)
        if ok:
            R.add_report(l["id"], user["id"], t(reason), details)
            ui.flash(t("r.confirmed"))
            st.rerun()
