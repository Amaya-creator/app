"""Connexion."""

import streamlit as st

from core import auth
from core import ui
from core.i18n import t

st.title(f"🔑 {t('nav.login')}")
st.caption(t("a.demo_hint"))

with st.form("login_form"):
    email = st.text_input(t("a.email"), key="lg_email",
                          placeholder="salma.benali@um5.ac.ma")
    password = st.text_input(t("a.password"), type="password", key="lg_pass")
    ok = st.form_submit_button(t("a.do_login"), type="primary", use_container_width=True)
if ok:
    success, msg = auth.login(email, password)
    if success:
        ui.flash(msg)
        ui.goto("views/home.py")
    else:
        st.error(msg)

st.page_link("views/register.py", label=t("a.no_account"), icon=":material/person_add:")

st.write("")
ui.alert(t("home.safety"))
