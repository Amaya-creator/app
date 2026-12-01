"""Premium — offre et abonnement. PROTOTYPE : le paiement est simulé (aucune donnée bancaire).

L'offre dépend du compte connecté : « Étudiant Premium » pour un étudiant, « Propriétaire
Premium » pour un propriétaire. Un visiteur voit les deux offres et doit se connecter.
"""

import html

import streamlit as st

from core import auth, premium, ui
from core.i18n import t

user = auth.current_user()
my_plan = premium.plan_for(user)          # offre de ce compte (None : visiteur)
subscribed = premium.plan_of(user)        # offre déjà souscrite

st.title(f"⭐ {t('pm.title')}")
ui.alert(f"🧪 <b>{t('pm.banner')}</b>", kind="info")
st.caption(t("pm.sub"))


def plan_card(plan: str, subscribed_here: bool = False) -> None:
    """Grande carte : nom de l'offre, prix en grand, liste de ce qui est inclus."""
    perks = "".join(
        f'<li><span class="check">✓</span> {html.escape(t(key))}</li>'
        for key in (f"pm.perk.{plan}.{i}" for i in range(1, 4)) if t(key) != key
    )
    price = premium.PLANS[plan]["price_mad"]
    state = (f'<div class="k-plan-state">{t("pm.active_title")}</div>' if subscribed_here else "")
    ui.render(
        f"""
        <div class="k-card k-plan">
            <div class="k-plan-name">⭐ {t('pm.plan.' + plan)}</div>
            <div class="k-plan-price">{price} DH<span> {t('pm.per_month')}</span></div>
            <div class="k-mini">{t('pm.fake_price')}</div>
            <ul class="k-perks">{perks}</ul>
            {state}
        </div>
        """
    )


st.write("")
if user is None:
    # Visiteur : les deux offres, puis connexion
    _, c1, c2, _ = st.columns([0.4, 1, 1, 0.4])
    for col, plan in zip((c1, c2), premium.PLANS):
        with col:
            plan_card(plan)
            if st.button(f"⭐ {t('pm.go')}", key=f"pm_go_{plan}", type="primary",
                         use_container_width=True):
                ui.flash(t("pm.err_login"))
                ui.goto("views/account.py")
    st.stop()

if my_plan is None:         # type de compte sans offre (ne devrait pas arriver)
    st.stop()

_, mid, _ = st.columns([1, 1.7, 1])
with mid:
    plan_card(my_plan, subscribed_here=bool(subscribed))

    if subscribed:
        st.caption(t("pm.active_since", since=(user.get("premium_since") or "")[:10]))
        if st.button(f"✖ {t('pm.cancel')}", key="pm_cancel_page", use_container_width=True):
            premium.cancel(user)
            ui.flash(t("pm.cancelled"))
            st.rerun()
        st.stop()

    # Le formulaire n'apparaît qu'après le clic sur « Passer Premium »
    if not st.session_state.get("pm_checkout"):
        if st.button(f"⭐ {t('pm.go')}", key="pm_go", type="primary", use_container_width=True):
            st.session_state["pm_checkout"] = True
            st.rerun()
        st.stop()

    st.subheader(f"🧾 {t('pm.confirm_title')}")
    with st.form("pm_form"):
        st.text_input(t("pm.email"), value=user["email"], disabled=True)
        st.caption(f"🔒 {t('pm.no_card')}")
        confirmed = st.form_submit_button(f"✅ {t('pm.confirm')}", type="primary",
                                          use_container_width=True)
    if confirmed:
        try:
            premium.subscribe(user, my_plan)
        except premium.PremiumError as err:
            st.error(t(err.key))
        else:
            st.session_state.pop("pm_checkout", None)
            ui.flash(t("pm.done"))
            st.rerun()
    if st.button(t("pm.cancel_checkout"), key="pm_cancel_checkout", use_container_width=True):
        st.session_state.pop("pm_checkout", None)
        st.rerun()
