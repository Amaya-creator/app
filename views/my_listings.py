"""Mes annonces — modifier, marquer comme louée, remettre en ligne, supprimer."""

import streamlit as st

from core import ads, auth
from core import listing_form as F
from core import listings as L
from core import premium
from core import ui
from core.i18n import t

st.title(f"🗂 {t('ml.title')}")
ads.show("banner", 0)

user = auth.current_user()
if user is None:
    st.warning(t("p.need_login"))
    if st.button(t("a.login_t"), type="primary"):
        ui.goto("views/account.py")
    st.stop()

# --------------------------------------------------------------------------- #
# Mode modification
# --------------------------------------------------------------------------- #
edit_id = st.session_state.get("edit_listing")
if edit_id:
    current = L.get_listing(int(edit_id), include_inactive=True)
    if not current or current["owner_id"] != user["id"]:
        st.session_state.pop("edit_listing", None)
        st.rerun()
    if st.button(f"← {t('ml.back')}"):
        st.session_state.pop("edit_listing", None)
        st.rerun()
    st.subheader(f"✏️ {current['title']}")
    submitted, data, keep, uploads = F.render(current["offer"], existing=current,
                                              premium_owner=premium.can_feature(user))
    if submitted:
        errors = L.update_listing(current["id"], user["id"], data, keep, uploads)
        if errors:
            for e in errors:
                st.error(e)
        else:
            F.clear(current)
            st.session_state.pop("edit_listing", None)
            ui.flash(t("p.updated"))
            st.rerun()
    st.stop()

# --------------------------------------------------------------------------- #
# Liste
# --------------------------------------------------------------------------- #
st.caption(t("ml.sub"))
if L.offer_for(user):
    if st.button(f"➕ {t('p.title' if L.offer_for(user) == 'propose' else 'p.title_cherche')}",
                 type="primary"):
        ui.goto("views/publish.py")
else:
    ui.alert(t("p.owner_pending"))

mine = L.my_listings(user["id"])
if not mine:
    st.info(t("p.none_yet"))

STATUS_PILL = {"active": "ok", "loue": "warn", "retire": "warn"}
for l in mine:
    st.write("")
    with st.container(border=True):
        left, right = st.columns([1.3, 1])
        with left:
            ui.render(ui.listing_card(l))
        with right:
            ui.render(f'<span class="k-pill {STATUS_PILL.get(l["status"], "warn")}">'
                      f'{t("l.status_" + l["status"])}</span>')
            if l["status"] == "retire":
                st.caption(t("ml.retire_info"))
            st.write("")
            if st.button(f"👁 {t('l.details')}", key=f"ml_view_{l['id']}",
                         use_container_width=True):
                ui.open_listing(l["id"])
            if st.button(f"✏️ {t('ml.edit')}", key=f"ml_edit_{l['id']}",
                         use_container_width=True):
                st.session_state["edit_listing"] = l["id"]
                st.rerun()
            if l["status"] == "active":
                if st.button(f"🔑 {t('p.mark_loue')}", key=f"ml_loue_{l['id']}",
                             use_container_width=True):
                    L.update_status(l["id"], user["id"], "loue")
                    ui.flash(t("p.updated"))
                    st.rerun()
            elif l["status"] == "loue":
                if st.button(f"♻️ {t('p.mark_active')}", key=f"ml_active_{l['id']}",
                             use_container_width=True):
                    L.update_status(l["id"], user["id"], "active")
                    ui.flash(t("p.updated"))
                    st.rerun()

            # Suppression en deux temps
            if st.session_state.get("ml_confirm_del") == l["id"]:
                st.warning(t("ml.confirm_delete"))
                c1, c2 = st.columns(2)
                if c1.button(t("ml.yes_delete"), key=f"ml_del_ok_{l['id']}", type="primary",
                             use_container_width=True):
                    L.delete_listing(l["id"], user["id"])
                    st.session_state.pop("ml_confirm_del", None)
                    ui.flash(t("p.deleted"))
                    st.rerun()
                if c2.button(t("r.cancel"), key=f"ml_del_no_{l['id']}",
                             use_container_width=True):
                    st.session_state.pop("ml_confirm_del", None)
                    st.rerun()
            elif st.button(f"🗑 {t('p.delete')}", key=f"ml_del_{l['id']}",
                           use_container_width=True):
                st.session_state["ml_confirm_del"] = l["id"]
                st.rerun()
