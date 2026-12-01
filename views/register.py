"""Inscription en deux étapes (choix du profil, puis informations et justificatifs)."""

import streamlit as st

from core import auth
from core import documents as D
from core import ui
from core.db import CITIES, UNIVERSITIES
from core.i18n import t

st.title(f"📝 {t('nav.register')}")

account_type = st.session_state.get("rg_type")

# --- Étape 1 : choix du profil ------------------------------------------
if account_type not in auth.ACCOUNT_TYPES:
    st.markdown(f"**{t('a.step1')}**")
    c1, c2 = st.columns(2)
    for col, value, icon in ((c1, "etudiant", "🎓"), (c2, "proprietaire", "🏠")):
        with col:
            ui.render(
                f"""
                <div class="k-card" style="box-shadow:none;text-align:center">
                    <div style="font-size:2rem">{icon}</div>
                    <h3>{t(f'a.type_{value}')}</h3>
                    <div class="k-mini">{t(f'a.type_{value}_desc')}</div>
                </div>
                """
            )
            if st.button(t(f"a.choose_{value}"), key=f"rg_pick_{value}",
                         type="primary", use_container_width=True):
                st.session_state["rg_type"] = value
                st.rerun()

# --- Étape 2 : informations + justificatifs -----------------------------
else:
    top1, top2 = st.columns([3, 1])
    with top1:
        st.markdown(f"**{t('a.step2')}** — {t(f'a.type_{account_type}')}")
    with top2:
        if st.button(t("a.change_type"), use_container_width=True):
            st.session_state.pop("rg_type", None)
            st.rerun()
    st.info(t("a.pending_info"))

    with st.form("register_form"):
        c1, c2 = st.columns(2)
        with c1:
            first_name = st.text_input(f"{t('a.first_name')} *", key="rg_first")
            email = st.text_input(f"{t('a.email')} *", key="rg_email",
                                  placeholder=t("a.email_ph"))
            pwd = st.text_input(f"{t('a.password')} *", type="password", key="rg_pwd")
        with c2:
            last_name = st.text_input(f"{t('a.last_name')} *", key="rg_last")
            phone = st.text_input(f"{t('a.phone')} *", key="rg_phone",
                                  placeholder="06 XX XX XX XX")
            pwd2 = st.text_input(f"{t('a.password2')} *", type="password", key="rg_pwd2")

        o1, o2 = st.columns(2)
        with o1:
            if account_type == "etudiant":
                university = st.selectbox(t("a.university_opt"), [None] + UNIVERSITIES,
                                          key="rg_uni", format_func=lambda v: v or "—")
            else:
                university = None
        with o2:
            city = st.selectbox(t("a.city_opt"), [None] + CITIES, key="rg_city",
                                format_func=lambda v: v or "—")

        st.write("")
        ui.section(t("d.title"))
        skip = st.checkbox(t("a.skip_verif"), key="rg_skip")
        st.caption(t("a.skip_verif_help"))
        st.caption(t("d.formats"))
        docs = {}
        for slot in D.SLOTS[account_type]:
            docs[slot] = ui.document_input(account_type, slot, key=f"rg_{slot}")
            st.write("")

        ok = st.form_submit_button(t("a.do_reg"), type="primary", use_container_width=True)

    if ok:
        success, msgs = auth.register(account_type, first_name, last_name, email, phone,
                                      pwd, pwd2, docs, university, city,
                                      skip_verification=skip)
        if success:
            for k in [k for k in st.session_state if k.startswith("rg_")]:
                del st.session_state[k]
            ui.flash(msgs[0])
            ui.goto("views/profile.py")
        else:
            for m in msgs:
                st.error(m)

st.page_link("views/account.py", label=t("a.have_account"), icon=":material/login:")

st.write("")
ui.alert(t("home.safety"))
