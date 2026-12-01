"""Publication : logement (propriétaire validé) ou « je cherche un colocataire » (étudiant)."""

import streamlit as st

from core import ads, auth
from core import listing_form as F
from core import listings as L
from core import premium
from core import ui
from core.i18n import t

user = auth.current_user()
offer = L.offer_for(user)

st.title(f"➕ {t('p.title' if offer != 'cherche' else 'p.title_cherche')}")
ads.show("banner", 0)

if user is None:
    st.warning(t("p.need_login"))
    if st.button(t("a.login_t"), type="primary"):
        ui.goto("views/account.py")
    st.stop()

if offer is None:
    ui.alert(t("p.owner_pending"))
    if st.button(f"👤 {t('nav.profile')}", type="primary"):
        ui.goto("views/profile.py")
    st.stop()

st.caption(t("p.sub" if offer == "propose" else "p.sub_cherche"))
st.write("")

submitted, data, _keep, uploads = F.render(offer, contact_phone=user.get("phone") or "",
                                           premium_owner=premium.can_feature(user))
if submitted:
    listing_id, errors = L.add_listing(user["id"], data, image_files=uploads)
    if errors:
        for e in errors:
            st.error(e)
    else:
        F.clear()
        ui.flash(t("p.done"))
        ui.open_listing(listing_id)

ui.alert(t("home.safety"), kind="info")
