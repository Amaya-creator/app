"""Premium — offres et abonnement. PROTOTYPE : le paiement est simulé (aucune donnée bancaire).

Chaque profil voit uniquement ses deux offres (Essentiel et Plus), côte à côte. Un visiteur voit
celles des deux profils (un onglet chacun) et doit se connecter pour choisir.
"""

import html

import streamlit as st

from core import auth, premium, ui
from core.i18n import t

user = auth.current_user()
subscribed = premium.plan_of(user)        # offre déjà souscrite (None : gratuit ou visiteur)
chosen = st.session_state.get("pm_checkout")

st.title(f"⭐ {t('pm.title')}")
ui.alert(f"🧪 <b>{t('pm.banner')}</b>", kind="info")
st.caption(t("pm.sub"))


def perks_of(account_type: str, plan: str) -> list[str]:
    """Clés i18n de ce que l'offre inclut."""
    if plan == "plus":
        return ["pm.perk.plus.1", f"pm.perk.plus.{account_type}.2"]
    return ["pm.perk.essentiel.1"]


def plan_card(account_type: str, plan: str, current: bool = False) -> None:
    """Carte d'une offre : nom, prix en grand, liste de ce qui est inclus (même gabarit pour les deux)."""
    perks = "".join(f'<li><span class="check">✓</span> {html.escape(t(key))}</li>'
                    for key in perks_of(account_type, plan))
    tag = (f'<span class="k-plan-tag">{t("pm.recommended")}</span>' if plan == "plus"
           else '<span class="k-plan-tag ph">&nbsp;</span>')
    state = f'<div class="k-plan-state">{t("pm.current")}</div>' if current else ""
    ui.render(
        f"""
        <div class="k-card k-plan{' rec' if plan == 'plus' else ''}">
            {tag}
            <div class="k-plan-name">⭐ {t('pm.plan.' + plan)}</div>
            <div class="k-plan-price">{premium.price(account_type, plan)} DH<span> {t('pm.per_month')}</span></div>
            <div class="k-mini">{t('pm.fake_price')}</div>
            <ul class="k-perks">{perks}</ul>
            {state}
        </div>
        """
    )


def offers(account_type: str) -> None:
    """Les deux cartes côte à côte, chacune avec « Choisir cette offre »."""
    cols = st.columns(2, gap="large")
    for col, plan in zip(cols, premium.TIERS):
        with col:
            current = user is not None and subscribed == plan
            plan_card(account_type, plan, current=current)
            if current:
                st.caption(t("pm.active_since", since=(user.get("premium_since") or "")[:10]))
            elif st.button(t("pm.choose"), key=f"pm_go_{account_type}_{plan}", type="primary",
                           use_container_width=True):
                if user is None:
                    ui.flash(t("pm.err_login"))
                    ui.goto("views/account.py")
                else:
                    st.session_state["pm_checkout"] = plan
                    st.rerun()


st.write("")
if user is None:
    # Visiteur : les offres des deux profils, puis connexion
    tab_s, tab_o = st.tabs([t("a.type_etudiant"), t("a.type_proprietaire")])
    with tab_s:
        offers("etudiant")
    with tab_o:
        offers("proprietaire")
    st.stop()

account_type = user["account_type"]
if not premium.offers_for(account_type):      # compte sans offre (ne devrait pas arriver)
    st.stop()

offers(account_type)

if subscribed and chosen is None:
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        if st.button(f"✖ {t('pm.cancel')}", key="pm_cancel_page", use_container_width=True):
            premium.cancel(user)
            ui.flash(t("pm.cancelled"))
            st.rerun()

# Le formulaire n'apparaît qu'après « Choisir cette offre »
if chosen in premium.TIERS:
    st.write("")
    _, mid, _ = st.columns([1, 1.7, 1])
    with mid:
        st.subheader(f"🧾 {t('pm.confirm_title')}")
        st.markdown(t("pm.chosen", plan=t("pm.plan." + chosen),
                      price=premium.price(account_type, chosen)))
        with st.form("pm_form"):
            st.text_input(t("pm.email"), value=user["email"], disabled=True)
            st.caption(f"🔒 {t('pm.no_card')}")
            confirmed = st.form_submit_button(f"✅ {t('pm.confirm')}", type="primary",
                                              use_container_width=True)
        if confirmed:
            try:
                premium.subscribe(user, chosen)
            except premium.PremiumError as err:
                st.error(t(err.key))
            else:
                st.session_state.pop("pm_checkout", None)
                ui.flash(t("pm.done"))
                st.rerun()
        if st.button(t("pm.cancel_checkout"), key="pm_cancel_checkout", use_container_width=True):
            st.session_state.pop("pm_checkout", None)
            st.rerun()
