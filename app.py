"""KariBe — logement étudiant au Maroc, sans agence.

Point d'entrée Streamlit : lance `streamlit run app.py`.
"""

import html
import random
from pathlib import Path

import streamlit as st

from core import ads, auth
from core import db
from core import messaging as M
from core import premium
from core import ui
from core.i18n import LANGS, t

ASSETS = Path(__file__).resolve().parent / "assets"
LOGO = ASSETS / "logo_karibe.png"        # logo KariBe ; absent -> repli sur logo.svg / emoji
FAVICON = ASSETS / "logo_karibe_favicon.png"   # oiseau + maison, carré : lisible en petit

st.set_page_config(
    page_title="KariBe — Logement étudiant au Maroc",
    page_icon=str(FAVICON) if FAVICON.exists() else (str(LOGO) if LOGO.exists() else "🏠"),
    layout="wide",
    initial_sidebar_state="expanded",
)

db.init_db()

st.session_state.setdefault("lang", "fr")
st.session_state.setdefault("user_id", None)

user = auth.current_user()

# Thème : profil > cookie > préférence système ; appliqué à chaque page
ui.init_theme(user)
ui.load_css()
role = user["account_type"] if user else "visiteur"     # 'visiteur' | 'etudiant' | 'proprietaire'
admin = auth.is_admin(user)

# --------------------------------------------------------------------------- #
# Logo tout en haut du menu
# --------------------------------------------------------------------------- #
if LOGO.exists():
    st.logo(str(LOGO), size="large", icon_image=str(LOGO))
else:
    st.logo(str(ASSETS / ("logo_dark.svg" if ui.is_dark() else "logo.svg")),
            size="large", icon_image=str(ASSETS / "logo_icon.svg"))


# --------------------------------------------------------------------------- #
# Pages. Toutes sont déclarées pour chaque profil (sinon un lien direct tomberait
# silencieusement sur l'accueil) ; celles qui ne le concernent pas sont masquées
# du menu puis refusées par le contrôle d'accès plus bas.
# --------------------------------------------------------------------------- #
def _logout() -> None:
    auth.logout()
    ui.flash("👋")
    st.switch_page("views/home.py")


unread = M.unread_total(user["id"]) if user else 0
inbox_title = t("nav.inbox") + (f" ({unread})" if unread else "")

# clé -> (script, titre, icône Material). Icônes monochromes : même taille, couleur du texte.
PAGES = {
    "home": ("views/home.py", t("nav.home"), "home"),
    "listings": ("views/listings.py", t("nav.listings"), "search"),
    "budget": ("views/budget.py", t("nav.budget"), "calculate"),
    "publish": ("views/publish.py", t("nav.publish"), "add_circle"),
    "my_listings": ("views/my_listings.py", t("ml.title"), "view_list"),
    "inbox": ("views/inbox.py", inbox_title, "chat"),
    "profile": ("views/profile.py", t("nav.profile"), "person"),
    "logout": (_logout, t("a.logout"), "logout"),
    "login": ("views/account.py", t("nav.login"), "login"),
    "register": ("views/register.py", t("nav.register"), "person_add"),
    "premium": ("views/premium.py", t("nav.premium"), "workspace_premium"),
    "admin": ("views/admin.py", t("nav.admin"), "admin_panel_settings"),
    "detail": ("views/listing_detail.py", t("l.details"), "home_work"),
    "about": ("views/about.py", t("nav.about"), "info"),
}

# Menu visible par profil : rubrique -> pages
if role == "etudiant":
    menu = {
        "": ["home"],
        t("nav.sec.find"): ["listings", "budget"],
        t("nav.sec.coloc"): ["publish", "my_listings"],
        t("nav.sec.exchanges"): ["inbox"],
        t("nav.sec.account"): ["premium", "profile", "logout"],
    }
elif role == "proprietaire":
    menu = {
        "": ["home", "listings"],
        t("nav.sec.housing"): ["publish", "my_listings"],
        t("nav.sec.exchanges"): ["inbox"],
        t("nav.sec.account"): ["premium", "profile", "logout"],
    }
else:
    menu = {"": ["home", "listings", "premium", "login", "register"]}
if admin:
    menu[t("nav.sec.admin")] = ["admin"]

# Qui peut ouvrir quoi (y compris par l'adresse directe)
LOGGED = {"etudiant", "proprietaire"}
ACCESS = {
    "home": {"visiteur"} | LOGGED,
    "detail": {"visiteur"} | LOGGED,
    "listings": {"visiteur"} | LOGGED,
    "budget": {"etudiant"},
    "publish": LOGGED,
    "my_listings": LOGGED,
    "inbox": LOGGED,
    "profile": LOGGED,
    "premium": {"visiteur"} | LOGGED,
    "logout": LOGGED,
    "login": {"visiteur"},
    "register": {"visiteur"},
    "admin": set(),          # administrateurs uniquement (voir plus bas)
    "about": {"visiteur"} | LOGGED,
}

shown = {k for keys in menu.values() for k in keys}


def _page(key: str) -> st.Page:
    target, title, icon = PAGES[key]
    return st.Page(target, title=title, icon=f":material/{icon}:", default=key == "home",
                   url_path="logout" if key == "logout" else None,
                   visibility="visible" if key in shown else "hidden")


P = {k: _page(k) for k in PAGES}
sections = {title: [P[k] for k in keys] for title, keys in menu.items()}
sections[""] = sections.get("", []) + [P[k] for k in P if k not in shown]

current = st.navigation(sections, expanded=True)
page_key = next((k for k, p in P.items() if p is current or p.url_path == current.url_path),
                "home")

# Rotation des publicités : un nouveau tirage à chaque changement de page (ou d'annonce
# consultée), stable tant qu'on reste dessus (les clics ne font pas changer les publicités).
_visit = (page_key, st.query_params.get("id"))
if st.session_state.get("_page_key") != _visit:
    st.session_state["_page_key"] = _visit
    st.session_state["_ad_seed"] = random.randrange(1_000_000_000)

# --------------------------------------------------------------------------- #
# Contrôle d'accès : page hors profil -> redirection avec un message
# --------------------------------------------------------------------------- #
allowed = admin if page_key == "admin" else role in ACCESS[page_key]
if not allowed:
    if page_key == "admin":
        notice, target = t("nav.only_admin"), "views/home.py"
    elif role == "visiteur":
        notice, target = t("nav.need_login"), "views/account.py"
    elif page_key in ("login", "register"):
        notice, target = t("nav.already_logged"), "views/home.py"
    elif role == "proprietaire":
        notice, target = t("nav.only_students"), "views/home.py"
    else:
        notice, target = t("nav.only_owners"), "views/home.py"
    st.session_state["nav_notice"] = notice
    st.switch_page(target)

# --------------------------------------------------------------------------- #
# Barre latérale sous le menu : compte connecté, puis langue et thème tout en bas
# --------------------------------------------------------------------------- #
with st.sidebar:
    if user:
        badge = ui.owner_badge(user["is_verified"], user.get("account_type"))
        if premium.is_premium(user):
            badge += " " + ui.premium_badge()
        ui.render(
            f"""
            <div class="k-nav-user">
                <b>{html.escape(user['full_name'])}</b>
                <div style="margin-top:.3rem">{badge}</div>
            </div>
            """
        )
    # « À propos » : dernier onglet, juste au-dessus de la langue et du thème (tous profils).
    # st.page_link n'expose pas la page active : la clé du conteneur sert au style.
    with st.container(key="nav_about_active" if page_key == "about" else "nav_about"):
        st.page_link(P["about"], label=t("nav.about"), icon=":material/info:")
    st.markdown('<div class="k-sep k-nav-sep"></div>', unsafe_allow_html=True)
    ads.show("side", index=1, user=user)       # au-dessus de la langue et du thème
    st.radio(
        t("lang.label"),
        options=list(LANGS),
        format_func=lambda k: LANGS[k],
        key="lang",
        horizontal=True,
        label_visibility="collapsed",
    )
    ui.toggle_dark(user["id"] if user else None)

# Messages de redirection et de confirmation, en tête de la page
notice = st.session_state.pop("nav_notice", None)
if notice:
    st.warning(notice, icon=":material/lock:")
flash = st.session_state.pop("flash", None)
if flash:
    st.success(flash)

current.run()
