"""Publicités FICTIVES de la version gratuite (marques inventées, aucun lien sortant).

Un seul composant, `show()`, est utilisé partout : mêmes emplacements, même aspect.
Chaque publicité porte la mention « Publicité » et un lien « Supprimer les publicités »
vers la page Premium. Rien ne s'affiche pour un compte Premium (statut lu en base à chaque
affichage : la publicité disparaît ou revient dès que le statut change), ni sur les pages de
NO_AD_PAGES.

Emplacements (`variant`) :
- "banner" : bandeau sous le titre de chaque page, et encart sous la description d'une annonce ;
- "side"   : petit encart du menu latéral ;
- "card"   : carte intercalée dans la grille des annonces.
"""

from __future__ import annotations

import html
import random

import streamlit as st

from . import auth, premium, ui
from .i18n import t

# Pages sans publicité : inscription, connexion, paiement Premium, À propos (clés de PAGES dans app.py)
NO_AD_PAGES = {"register", "login", "premium", "about"}

# Marques entièrement inventées : déménagement, internet, ameublement, restauration.
ADS = [
    {"icon": "🚚", "brand": "Déména'Go Campus", "title": "Déménage ta chambre sans stress",
     "text": "Camionnette + 2 aides à partir de 150 DH. Réservation en 2 minutes.",
     "cta": "Voir les tarifs", "tint": "#e0f2fe"},
    {"icon": "📶", "brand": "FibraNet Étudiant", "title": "La fibre pour ta colocation",
     "text": "Wifi illimité à partager entre colocataires, sans engagement, dès 99 DH/mois.",
     "cta": "Tester mon éligibilité", "tint": "#ede9fe"},
    {"icon": "🛋️", "brand": "Meubl'Atlas Étud", "title": "Meuble ton studio pour moins cher",
     "text": "Lit, bureau et armoire livrés sous 48 h. Packs étudiants à prix doux.",
     "cta": "Découvrir les packs", "tint": "#fef3c7"},
    {"icon": "🍲", "brand": "Mange'Campus Box", "title": "Des repas maison, livrés à la fac",
     "text": "Formules déjeuner dès 25 DH, livrées dans ta résidence ou ton amphi.",
     "cta": "Voir le menu", "tint": "#dcfce7"},
    {"icon": "🥙", "brand": "Dar Mijoté Étudiant", "title": "Le plat du jour à prix étudiant",
     "text": "Tajine, couscous et sandwichs à emporter. -10 % avec ta carte étudiant.",
     "cta": "Voir les plats", "tint": "#ffe4e6"},
]


def enabled(user: dict | None) -> bool:
    """Faut-il afficher des publicités à ce compte, sur cette page ?"""
    page = st.session_state.get("_page_key")
    if page and page[0] in NO_AD_PAGES:
        return False
    return premium.show_ads(user)


def pick(index: int = 0) -> dict:
    """Publicité de l'emplacement `index`. L'ordre est tiré au hasard à chaque nouvelle page
    (graine `_ad_seed`, voir app.py) puis reste stable tant qu'on reste sur la page : pas de
    scintillement quand on clique, et des emplacements différents affichent des publicités
    différentes."""
    order = list(range(len(ADS)))
    random.Random(st.session_state.get("_ad_seed", 0)).shuffle(order)
    return ADS[order[index % len(ADS)]]


def _html(ad: dict, variant: str) -> str:
    return (
        f'<div class="k-ad {variant}" style="background:{ad["tint"]}">'
        f'<span class="k-ad-tag">{t("ads.tag")}</span>'
        f'<div class="k-ad-main"><span class="k-ad-icon">{ad["icon"]}</span>'
        f'<div class="k-ad-body"><b>{html.escape(ad["brand"])}</b>'
        f'<div class="k-ad-title">{html.escape(ad["title"])}</div>'
        f'<div class="k-ad-text">{html.escape(ad["text"])}</div></div>'
        f'<span class="k-ad-cta">{html.escape(ad["cta"])}</span></div>'
        f'<div class="k-ad-note">{t("ads.fictive")}</div>'
        f'</div>'
    )


def show(variant: str = "banner", index: int = 0, user: dict | None = None) -> None:
    """Affiche une publicité (ou rien). `index` distingue les emplacements d'une même page."""
    user = user if user is not None else auth.current_user()
    if not enabled(user):
        return
    ui.render(_html(pick(index), variant))
    # Navigation interne (st.page_link) : un lien HTML rechargerait la page et ferait
    # perdre la session (déconnexion)
    with st.container(key=f"adlink_{variant}_{index}"):
        try:
            st.page_link("views/premium.py", label=t("ads.remove"), icon=":material/star:")
        except Exception:      # page hors navigation (tests unitaires d'une page seule)
            st.caption(t("ads.remove"))
