"""À propos — présentation de KariBe et de l'équipe."""

import base64
import html
import io
import re
import unicodedata
from pathlib import Path

import streamlit as st

from core import ads, ui
from core.i18n import t

# Photos de l'équipe : assets/equipe/<prenom-nom>.jpg (ou .jpeg, .png, .webp)
TEAM_DIR = Path(__file__).resolve().parent.parent / "assets" / "equipe"
TEAM = ["Oumayma bettar", "salma bourhouch", "aicha el Kadiri", "naima Bigdad", "aya Dahmane"]
PHOTO_EXT = (".jpg", ".jpeg", ".png", ".webp")


def slug(name: str) -> str:
    """« aicha el Kadiri » -> « aicha-el-kadiri » (nom de fichier attendu pour la photo)."""
    ascii_ = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")


def initials(name: str) -> str:
    parts = name.split()
    return (parts[0][0] + parts[-1][0]).upper() if len(parts) > 1 else parts[0][:2].upper()


@st.cache_data(show_spinner=False)
def _photo_uri(path: str, mtime: float) -> str | None:
    """Photo recadrée en carré et réduite (data-URI). `mtime` invalide le cache au remplacement."""
    from PIL import Image, ImageOps

    try:
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            img = ImageOps.fit(img, (240, 240))
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=85)
    except Exception:
        return None
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()


def photo_of(name: str) -> str | None:
    for ext in PHOTO_EXT:
        p = TEAM_DIR / (slug(name) + ext)
        if p.exists():
            return _photo_uri(str(p), p.stat().st_mtime)
    return None


def team_cards() -> str:
    cards = []
    for name in TEAM:
        uri = photo_of(name)
        avatar = (f'<img class="k-avatar" src="{uri}" alt="{html.escape(name)}">' if uri
                  else f'<div class="k-avatar k-avatar-empty">{initials(name)}</div>')
        cards.append(f'<div class="k-member">{avatar}'
                     f'<div class="k-member-name">{html.escape(name)}</div></div>')
    return f'<div class="k-team">{"".join(cards)}</div>'


st.title(f"ℹ️ {t('ab.title')}")
ads.show("banner", 0)

ui.section(t("ab.who_t"))
st.markdown(t("ab.who"))
ui.render(team_cards())

for key in ("problem", "solution", "how", "finance", "goal"):
    ui.section(t(f"ab.{key}_t"))
    st.markdown(t(f"ab.{key}"))
