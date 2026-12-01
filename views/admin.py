"""Administration — contrôle des justificatifs et validation / refus des comptes."""

import html

import streamlit as st

from core import ads, auth
from core import documents as D
from core import reviews as RV
from core import ui
from core.i18n import t

st.title(f"🛡️ {t('ad.title')}")
ads.show("banner", 0)

admin = auth.current_user()
if not auth.is_admin(admin):
    # Double contrôle : la page n'est pas dans le menu, mais l'URL reste devinable
    st.error(t("ad.forbidden"))
    st.stop()

st.caption(t("ad.sub"))

section = st.radio("section", ["accounts", "reviews"], horizontal=True, key="ad_section",
                   label_visibility="collapsed",
                   format_func=lambda s: t("ad.sec_" + s))
if section == "reviews":
    # Modération des avis : signalés (à examiner) et masqués (à rétablir si besoin)
    reported = RV.reported(admin)
    hidden = RV.hidden(admin)
    view = st.radio(
        "avis", ["reported", "hidden"], horizontal=True, key="ad_rv_view", label_visibility="collapsed",
        format_func=lambda v: t("rv.ad_reported", n=len(reported)) if v == "reported"
        else t("rv.ad_hidden", n=len(hidden)),
    )
    items = reported if view == "reported" else hidden
    if not items:
        st.info(t("rv.ad_none"))
    for rv in items:
        with st.container(border=True):
            demo = (f'<span class="k-pill demo">🧪 {t("rv.sample")}</span>' if rv["is_sample"] else "")
            comment = (html.escape(rv["comment"]).replace("\n", "<br>") if rv.get("comment") else "—")
            reasons = " · ".join(t(r) for r in rv.get("reasons", []))
            ui.render(
                f"""
                <div style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:center">
                    <b>{html.escape(rv['author_name'])}</b> {ui.stars(RV.overall(rv))}
                    <b>{ui.fmt_rating(RV.overall(rv))}</b>
                    <span class="k-mini">· {ui.fmt_day(rv['created_at'])} · {t('rv.ad_on')} :
                    {html.escape(rv['listing_title'])}</span> {demo}
                </div>
                <div class="k-review-crit">{"".join(
                    f'<span class="k-mini">{t("rv.c." + k)} {ui.stars(rv[c])}</span>' for k, c in RV.CRITERIA)}</div>
                <div style="margin-top:.4rem">{comment}</div>
                {f'<div class="k-mini" style="margin-top:.4rem">🚩 {html.escape(reasons)}</div>' if reasons else ""}
                """
            )
            c1, c2 = st.columns(2)
            with c1:
                if view == "reported":
                    if st.button(f"🙈 {t('rv.ad_hide')}", key=f"rv_hide_{rv['id']}", type="primary",
                                 use_container_width=True):
                        RV.set_hidden(admin, rv["id"], True)
                        ui.flash(t("rv.ad_hidden_ok"))
                        st.rerun()
                elif st.button(f"👁 {t('rv.ad_restore')}", key=f"rv_show_{rv['id']}", type="primary",
                               use_container_width=True):
                    RV.set_hidden(admin, rv["id"], False)
                    ui.flash(t("rv.ad_restored_ok"))
                    st.rerun()
            with c2:
                if view == "reported" and st.button(f"✔️ {t('rv.ad_dismiss')}",
                                                    key=f"rv_ok_{rv['id']}", use_container_width=True):
                    RV.dismiss_reports(admin, rv["id"])
                    ui.flash(t("rv.ad_dismissed_ok"))
                    st.rerun()
    st.stop()

if not D.key_is_configured():
    ui.alert(t("ad.key_warning"))

STATUSES = ("en_attente", "refuse", "valide")
counts = {s: len(auth.list_accounts(s)) for s in STATUSES}
status = st.radio(
    t("ad.filter"), STATUSES, horizontal=True, key="ad_status",
    format_func=lambda s: f"{t('ad.status.' + s)} ({counts[s]})",
)

accounts = auth.list_accounts(status)
if not accounts:
    st.info(t("pr.none"))

for acc in accounts:
    missing = D.missing_slots(acc)
    icon = "🎓" if acc["account_type"] == "etudiant" else "🏠"
    flag = f" · ⚠️ {t('ad.incomplete')}" if missing else ""
    type_label = t("a.type_" + acc["account_type"])
    with st.expander(f"{icon} {acc['full_name']} — {acc['email']}{flag}"):
        ui.render(
            f"""
            <div class="k-mini">
                <b>{type_label}</b> ·
                📞 {html.escape(acc.get('phone') or '—')} ·
                📍 {html.escape(acc.get('city') or '—')} ·
                🎓 {html.escape(acc.get('university') or '—')} ·
                🗓 {acc['created_at'][:10]}
            </div>
            """
        )
        if acc.get("rejection_reason"):
            st.caption(f"{t('ad.last_reason')} : {acc['rejection_reason']}")

        docs = D.list_for(acc["id"])
        for slot in missing:
            st.warning(t("d.err_slot", slot=t(f"d.slot.{slot}")))

        # Déchiffrement à la demande seulement (pas à chaque rechargement de la page)
        if docs and st.toggle(t("ad.show_docs", n=len(docs)), key=f"ad_show_{acc['id']}"):
            for d in docs:
                slot_label = t("d.slot." + d["slot"])
                kind_label = t("d.kind." + d["kind"])
                st.markdown(f"**{slot_label}** — {kind_label} "
                            f"· {d['size'] // 1024} Ko · {d['uploaded_at'][:10]}")
                content = D.read_for_admin(admin, d["id"])
                if content is None:
                    st.error(t("ad.doc_unreadable"))
                    continue
                data, mime, name = content
                if mime.startswith("image/"):
                    st.image(data, width="stretch")
                st.download_button(f"⬇️ {name}", data, file_name=name, mime=mime,
                                   key=f"ad_dl_{d['id']}", on_click="ignore")

        st.write("")
        if acc["id"] == admin["id"]:
            st.caption(t("ad.self"))
            continue
        c1, c2 = st.columns([1, 2])
        with c1:
            if status != "valide" and st.button(
                f"✅ {t('ad.approve')}", key=f"ad_ok_{acc['id']}", type="primary",
                use_container_width=True, disabled=bool(missing),
            ):
                auth.review(admin, acc["id"], approve=True)
                ui.flash(t("ad.approved", name=acc["full_name"]))
                st.rerun()
        with c2:
            reason = st.text_area(t("ad.reason"), key=f"ad_reason_{acc['id']}", height=70,
                                  placeholder=t("ad.reason_ph"))
            if st.button(f"❌ {t('ad.reject')}", key=f"ad_ko_{acc['id']}",
                         use_container_width=True):
                if not reason.strip():
                    st.error(t("ad.reason_required"))
                else:
                    auth.review(admin, acc["id"], approve=False, reason=reason)
                    ui.flash(t("ad.rejected", name=acc["full_name"]))
                    st.rerun()
