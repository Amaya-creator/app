"""Composants visuels partagés (cartes, barres de fiabilité, titres de section)."""

from __future__ import annotations

import html
from datetime import date, datetime
from pathlib import Path

import streamlit as st

from . import documents
from . import images
from . import listings as L
from .i18n import brand, t

CSS_PATH = Path(__file__).resolve().parent.parent / "assets" / "style.css"
DARK_CSS_PATH = Path(__file__).resolve().parent.parent / "assets" / "dark.css"

# Le choix clair/sombre vit dans une clé de session ordinaire (_THEME_KEY), jamais dans
# l'état du bouton lui-même : Streamlit efface l'état des widgets lors d'un st.switch_page
# (boutons internes, redirections, connexion), ce qui remettait le thème en clair.
_THEME_KEY = "theme_dark"
_TOGGLE_KEY = "theme_toggle"
_COOKIE = "edudar_theme"
_COOKIE_PENDING = "_theme_cookie_pending"
_SYNCED_USER = "_theme_synced_user"


def is_dark() -> bool:
    """Mode sombre actif pour cette session ?"""
    return bool(st.session_state.get(_THEME_KEY, False))


def _save_to_profile(user_id: int | None, dark: bool) -> None:
    if user_id:
        from . import db

        conn = db.get_conn()
        conn.execute("UPDATE users SET theme = ? WHERE id = ?",
                     ("dark" if dark else "light", user_id))
        conn.commit()


def init_theme(user: dict | None) -> None:
    """Fixe le thème de la session, à appeler avant load_css() sur chaque page.

    Ordre de priorité : profil de l'utilisateur connecté > cookie du navigateur >
    préférence système (première visite).
    """
    if _THEME_KEY not in st.session_state:
        try:
            saved = st.context.cookies.get(_COOKIE)
        except Exception:
            saved = None
        if saved in ("dark", "light"):
            st.session_state[_THEME_KEY] = saved == "dark"
        else:
            try:
                st.session_state[_THEME_KEY] = st.context.theme.type == "dark"
            except Exception:          # contexte indisponible (tests, bare mode)
                st.session_state[_THEME_KEY] = False

    # Connexion (ou changement de compte) : le choix enregistré dans le profil l'emporte ;
    # s'il n'y en a pas encore, on y enregistre le choix actuel.
    if user and st.session_state.get(_SYNCED_USER) != user["id"]:
        if user.get("theme") in ("dark", "light"):
            st.session_state[_THEME_KEY] = user["theme"] == "dark"
            st.session_state[_COOKIE_PENDING] = True
        else:
            _save_to_profile(user["id"], is_dark())
        st.session_state[_SYNCED_USER] = user["id"]
    elif not user:
        st.session_state.pop(_SYNCED_USER, None)


def _on_toggle(user_id: int | None) -> None:
    dark = bool(st.session_state.get(_TOGGLE_KEY))
    st.session_state[_THEME_KEY] = dark
    st.session_state[_COOKIE_PENDING] = True
    _save_to_profile(user_id, dark)


def toggle_dark(user_id: int | None = None) -> None:
    """Bouton clair/sombre de la barre latérale (reflète toujours le choix de la session)."""
    if st.session_state.get(_TOGGLE_KEY) != is_dark():
        st.session_state[_TOGGLE_KEY] = is_dark()
    st.toggle(
        f"🌙 {t('theme.dark')}" if not is_dark() else f"☀️ {t('theme.light')}",
        key=_TOGGLE_KEY,
        help=t("theme.help"),
        on_change=_on_toggle,
        args=(user_id,),
    )
    # Mémorise le choix dans le navigateur (survit au rechargement de la page)
    if st.session_state.pop(_COOKIE_PENDING, False):
        value = "dark" if is_dark() else "light"
        with st.container(key="theme_cookie"):
            st.html(
                f"<script>document.cookie = '{_COOKIE}={value}; path=/; "
                f"max-age=31536000; SameSite=Lax';</script>",
                unsafe_allow_javascript=True,
            )


def load_css() -> None:
    css = CSS_PATH.read_text(encoding="utf-8")
    if is_dark() and DARK_CSS_PATH.exists():
        css += "\n\n" + DARK_CSS_PATH.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def _flatten(markup: str) -> str:
    """Aplatit un bloc HTML en une seule ligne.

    Markdown termine un bloc HTML à la première ligne vide : une ligne vide,
    même remplie d'espaces, couperait la carte et ferait afficher la suite
    comme du code. On supprime donc les lignes vides et l'indentation.
    """
    return " ".join(line.strip() for line in markup.strip().splitlines() if line.strip())


def render(markup: str) -> None:
    """st.markdown pour un bloc HTML multi-lignes, sans rupture de bloc."""
    st.markdown(_flatten(markup), unsafe_allow_html=True)


def goto(page_path: str) -> None:
    """Navigation programmatique vers une page de st.navigation."""
    try:
        st.switch_page(page_path)
    except Exception:
        st.rerun()


def open_listing(listing_id: int) -> None:
    """Ouvre la page de détail d'une annonce (lien partageable ?id=…)."""
    try:
        st.switch_page("views/listing_detail.py", query_params={"id": str(listing_id)})
    except Exception:
        st.rerun()


def _dt(iso: str) -> datetime | None:
    try:
        return datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None


def fmt_day(iso: str) -> str:
    """« Aujourd'hui », « Hier » ou la date (jj/mm/aaaa) d'un horodatage ISO."""
    d = _dt(iso)
    if not d:
        return ""
    delta = (date.today() - d.date()).days
    if delta == 0:
        return t("m.today")
    if delta == 1:
        return t("m.yesterday")
    return d.strftime("%d/%m/%Y")


def fmt_time(iso: str) -> str:
    d = _dt(iso)
    return d.strftime("%H:%M") if d else ""


def fmt_short(iso: str) -> str:
    """Heure si c'est aujourd'hui, sinon la date courte (liste des conversations)."""
    d = _dt(iso)
    if not d:
        return ""
    return d.strftime("%H:%M") if d.date() == date.today() else d.strftime("%d/%m/%Y")


def flash(message: str) -> None:
    st.session_state["flash"] = message


# --------------------------------------------------------------------------- #
# En-têtes
# --------------------------------------------------------------------------- #
def brand_block() -> None:
    render(
        f"""
        <div class="k-brand">
            <div class="logo">🏠</div>
            <div>
                <div class="name">{brand()}</div>
                <div class="sub">{t('brand.sub')}</div>
            </div>
        </div>
        """
    )


HERO_IMAGE = Path(__file__).resolve().parent.parent / "assets" / "accueil.jpg"
# Voile vert foncé semi-transparent : garde le texte blanc lisible sur la photo
HERO_OVERLAY = ("linear-gradient(120deg, rgba(17,94,89,.94) 0%, rgba(15,118,110,.82) 45%, "
                "rgba(19,78,74,.55) 100%)")


@st.cache_data(show_spinner=False)
def _hero_image_uri(mtime: float) -> str:
    """Photo du bandeau en data-URI (Streamlit ne sert pas les fichiers locaux)."""
    import base64

    return "data:image/jpeg;base64," + base64.b64encode(HERO_IMAGE.read_bytes()).decode()


def hero() -> None:
    style = ""
    if HERO_IMAGE.exists():
        uri = _hero_image_uri(HERO_IMAGE.stat().st_mtime)
        style = f' style="background-image:{HERO_OVERLAY}, url({uri})"'
    render(
        f"""
        <div class="k-hero k-hero-photo"{style}>
            <h1>{t('home.title')}</h1>
            <p>{t('home.sub')}</p>
            <div class="k-tags">
                <span class="k-tag">🏠 {t('home.tag1')}</span>
                <span class="k-tag">🎓 {t('home.tag2')}</span>
                <span class="k-tag">🛡️ {t('home.tag3')}</span>
                <span class="k-tag">💬 {t('home.tag4')}</span>
            </div>
        </div>
        """
    )


def section(title: str, hint: str = "") -> None:
    right = f'<span class="hint">{html.escape(hint)}</span>' if hint else ""
    render(
        f'<div class="k-section"><div class="bar"></div><h2>{html.escape(title)}</h2>{right}</div>'
    )


def stat_tiles(stats: dict[str, object]) -> None:
    """Cartes de chiffres : {titre: valeur} — titre en petit au-dessus, chiffre en grand."""
    tiles = "".join(
        f'<div class="k-stat"><div class="l">{html.escape(str(label))}</div>'
        f'<div class="v">{html.escape(str(value))}</div></div>'
        for label, value in stats.items()
    )
    render(f'<div class="k-stats">{tiles}</div>')


def trust_bar(score: int, label: str = "") -> str:
    """Score de confiance : étiquette lisible, bulle d'aide (ⓘ) et barre colorée selon le niveau
    (vert / orange / rouge, voir listings.trust_color)."""
    color = L.trust_color(score)
    name = html.escape(label or t("l.trust_label"))
    tip = html.escape(t("l.trust_help"), quote=True)
    return (
        f'<div class="k-trust-box">'
        f'<div class="k-trust-label"><span>🛡️ {name} : <b style="color:{color}">{score}/100</b></span>'
        f'<span class="k-info" title="{tip}" aria-label="{tip}" tabindex="0">ⓘ</span></div>'
        f'<div class="k-trust"><div class="track">'
        f'<div class="fill" style="width:{score}%;background:{color}"></div></div></div></div>'
    )


def fmt_rating(value: float) -> str:
    """4.25 -> « 4,3 » (virgule décimale)."""
    return f"{value:.1f}".replace(".", ",")


def stars(value: float) -> str:
    """Étoiles pleines/vides arrondies à l'entier le plus proche."""
    full = max(0, min(5, round(value)))
    return (f'<span class="k-stars" title="{fmt_rating(value)} / 5">'
            f'{"★" * full}<span class="off">{"★" * (5 - full)}</span></span>')


def rating_line(l: dict) -> str:
    """« ★ 4,2 · 6 avis » ou « Pas encore d'avis ». Vide pour une recherche de colocataire
    (pas de logement à noter)."""
    if l.get("offer") != "propose":
        return ""
    n = l.get("review_count") or 0
    if not n:
        return f'<div class="k-rating none">{t("rv.no_reviews")}</div>'
    return (f'<div class="k-rating"><span class="k-stars">★</span> '
            f'<b>{fmt_rating(l["review_avg"])}</b> · {t("rv.count", n=n)}</div>')


def premium_badge() -> str:
    return f'<span class="k-pill premium">⭐ {t("pm.badge")}</span>'


def owner_badge(is_verified: bool, account_type: str | None) -> str:
    """Badge d'un membre : étudiant ou propriétaire, validé ou non."""
    if account_type == "proprietaire":
        if is_verified:
            return f'<span class="k-pill owner">🏠 {t("l.owner_badge")}</span>'
        return f'<span class="k-pill warn">⏳ {t("l.owner_unverified_badge")}</span>'
    if is_verified:
        return f'<span class="k-pill ok">✅ {t("l.verified_badge")}</span>'
    return f'<span class="k-pill warn">⚠️ {t("l.unverified_badge")}</span>'


def document_input(account_type: str, slot: str, key: str) -> tuple[str, object]:
    """Choix du type de justificatif (si plusieurs) + téléversement. Retourne (type, fichier)."""
    kinds = documents.SLOTS[account_type][slot]
    st.markdown(f"**{t(f'd.slot.{slot}')}** \\*")
    if len(kinds) > 1:
        kind = st.radio(t("d.choose"), kinds, key=f"{key}_kind",
                        format_func=lambda k: t(f"d.kind.{k}"))
    else:
        kind = kinds[0]
    # Toutes les consignes d'un coup : dans un st.form, le choix ne relance pas la page
    today = date.today()
    start = today.year if today.month >= 9 else today.year - 1
    hints = [
        (k, t(f"d.hint.{k}", year=f"{start}-{start + 1}")) for k in kinds
    ]
    hints = [(k, h) for k, h in hints if h != f"d.hint.{k}"]
    if len(kinds) > 1:
        for k, h in hints:
            st.caption(f"• **{t(f'd.kind.{k}')}** : {h}")
    elif hints:
        st.caption(hints[0][1])
    uploaded = st.file_uploader(
        t("d.upload"), type=documents.UPLOAD_TYPES, key=f"{key}_file", help=t("d.formats"),
    )
    return kind, uploaded


def alert(message: str, kind: str = "") -> None:
    render(
        f'<div class="k-alert {kind}">{message}</div>',
    )


def info_line(message: str, icon: str = "ℹ️") -> None:
    render(f'<div class="k-mini">{icon} {message}</div>')


# --------------------------------------------------------------------------- #
# Carte d'annonce
# --------------------------------------------------------------------------- #
def listing_card(l: dict) -> str:
    """Rendu HTML d'une annonce (à placer dans une colonne)."""
    icon = L.TYPE_ICONS.get(l["listing_type"], "🏠")
    offer = t("l.offer_propose") if l["offer"] == "propose" else t("l.offer_cherche")
    charges = (
        f'<span class="k-pill charges">💡 {t("l.charges_incl")}</span>'
        if l["charges_incl"]
        else f'<span class="k-pill warn">⚡ {t("l.charges_extra")}</span>'
    )
    furn = t("l.furnished") if l["furnished"] else t("l.unfurnished")
    quartier = f' — {html.escape(l["quartier"])}' if l.get("quartier") else ""
    desc = html.escape((l.get("description") or "")[:220])
    score = L.trust_score(l)

    status_badge = ""
    if l.get("status") == "loue":
        status_badge = f'<span class="k-pill warn">{t("l.status_loue")}</span>'
    if st.session_state.get("user_id") and st.session_state.get("user_id") == l.get("owner_id"):
        status_badge = f'<span class="k-pill owner">{t("l.mine")}</span>' + status_badge
    if l.get("is_featured"):
        status_badge = f'<span class="k-pill featured">⭐ {t("pm.featured_badge")}</span>' + status_badge

    photo = ""
    thumb = images.data_uri(l["images"][0]) if l.get("images") else None
    if not thumb and l.get("image_url"):
        thumb = l["image_url"]
    if thumb:
        photo = f'<div class="k-photo"><img src="{html.escape(thumb, quote=True)}" alt=""></div>'

    return _flatten(f"""
    <div class="k-card">
        {photo}
        <div class="k-top">
            <div>
                <span class="k-pill type">{icon} {html.escape(l['listing_type'])}</span>
                <span class="k-pill offer">{html.escape(offer)}</span>
            </div>
            {status_badge}
        </div>
        <h3>{html.escape(l['title'])}</h3>
        <div class="k-loc">📍 {html.escape(l['city'])}{quartier} · {t('l.posted', d=L.rel_time(l['created_at']))}</div>
        <div class="k-desc">{desc}</div>
        <div style="display:flex;align-items:center;gap:.5rem;flex-wrap:wrap;margin-top:.45rem">
            <div class="k-price">{L.fmt_mad(l['price_mad'])}<span> {t('l.per_month')}</span></div>
            <span class="k-pill" style="background:#f5f5f4;color:#57534e">🛋 {html.escape(furn)}</span>
            {charges}
        </div>
        {rating_line(l)}
        <div class="k-foot">
            {trust_bar(score)}
            <div class="k-mini">👁 {l['views']}</div>
        </div>
    </div>
    """)
