"""Mes conversations — échanges autour d'une annonce, entre ses deux participants."""

import html

import streamlit as st

from core import ads, auth
from core import listings as L
from core import messaging as M
from core import ui
from core.i18n import t

st.title(f"✉️ {t('m.title')}")
ads.show("banner", 0)
st.caption(t("m.sub"))

user = auth.current_user()
if user is None:
    st.warning(t("m.need_login"))
    if st.button(t("a.login_t"), type="primary"):
        ui.goto("views/account.py")
    st.stop()

# --------------------------------------------------------------------------- #
# Conversation demandée depuis une annonce (« Contacter ») : existante ou à créer
# --------------------------------------------------------------------------- #
compose = None
if st.session_state.get("compose_listing"):
    listing = L.get_listing(int(st.session_state["compose_listing"]))
    existing = M.find_conversation(listing["id"], user["id"]) if listing else None
    if existing:
        st.session_state["active_conv"] = existing
        st.session_state.pop("compose_listing", None)
    elif listing and M.start_error(user, listing) is None:
        compose = listing
    else:
        st.session_state.pop("compose_listing", None)

# Conversation ouverte : lue avant de calculer les compteurs de non-lus
active_id = st.session_state.get("active_conv")
if active_id and not M.can_access(active_id, user["id"]):
    st.session_state.pop("active_conv", None)
    active_id = None
if active_id and not compose:
    M.mark_read(active_id, user["id"])

convs = M.list_conversations(user["id"])
left, right = st.columns([1.05, 2], gap="large")

# --------------------------------------------------------------------------- #
# Liste des conversations
# --------------------------------------------------------------------------- #
with left:
    ui.section(t("m.conversations"), hint=t("m.unread", n=sum(c["unread"] for c in convs)))
    if not convs and not compose:
        st.info(t("m.empty"))
        st.caption(t("m.empty_hint"))
        if st.button(f"🔍 {t('home.cta')}", use_container_width=True):
            ui.goto("views/listings.py")
    for c in convs:
        active = active_id == c["id"] and not compose
        gone = c["listing_status"] == "supprime"
        title = c["listing_title"] + (f" ({t('m.no_listing')})" if gone else "")
        unread = f" · **{t('m.unread', n=c['unread'])}**" if c["unread"] else ""
        label = f"{'🔵' if c['unread'] else '⚪'} {title}{unread}"
        if st.button(label, key=f"conv_{c['id']}", use_container_width=True,
                     type="primary" if active else "secondary"):
            st.session_state["active_conv"] = c["id"]
            st.session_state.pop("compose_listing", None)
            st.rerun()
        when = ui.fmt_short(c["last_at"]) if c.get("last_at") else ""
        st.caption(f"👤 {c['other_name']} · {when}")
        if c.get("last_body"):
            st.caption(f"💬 {c['last_body'][:70]}")
        st.write("")


def _header(title: str, other_name: str, other_verified, other_type, listing_id: int,
            listing_status: str) -> None:
    ui.render(
        f"""
        <div class="k-card" style="box-shadow:none;padding:.8rem 1rem">
            <div style="display:flex;justify-content:space-between;gap:.6rem;flex-wrap:wrap">
                <div><b>👤 {html.escape(other_name)}</b>
                    {ui.owner_badge(other_verified, other_type)}
                </div>
                <div class="k-mini">🏠 {html.escape(title)}</div>
            </div>
        </div>
        """
    )
    if listing_status == "supprime":
        st.warning(t("m.listing_deleted"))
    elif listing_status != "active":
        st.warning(t("m.listing_gone"))
    elif st.button(f"🏠 {t('m.see_listing')}", key=f"see_l_{listing_id}"):
        ui.open_listing(listing_id)


@st.fragment(run_every=10)
def _thread(conv_id: int, other_name: str) -> None:
    """Fil de discussion, rafraîchi toutes les 10 s sans recharger la page."""
    if not M.can_access(conv_id, user["id"]):
        return
    M.mark_read(conv_id, user["id"])
    parts, day = [], None
    for m in M.messages_of(conv_id, user["id"]):
        d = ui.fmt_day(m["created_at"])
        if d != day:
            parts.append(f'<div class="k-day">{html.escape(d)}</div>')
            day = d
        mine = m["sender_id"] == user["id"]
        who = t("m.me") if mine else other_name
        body = html.escape(m["body"]).replace("\n", "<br>")
        parts.append(
            f'<div class="k-msg {"me" if mine else "them"}">'
            f'<div class="who">{html.escape(who)} · {ui.fmt_time(m["created_at"])}</div>'
            f"{body}</div>"
        )
    ui.render(f'<div class="k-thread">{"".join(parts)}</div>')


# --------------------------------------------------------------------------- #
# Panneau de droite : nouvelle conversation, ou fil existant
# --------------------------------------------------------------------------- #
with right:
    conv = next((c for c in convs if c["id"] == active_id), None)

    if compose:
        _header(compose["title"], compose["owner_name"], compose["owner_verified"],
                compose.get("owner_type"), compose["id"], compose["status"])
        st.caption(t("m.new_conv"))
        with st.form("first_msg_form", clear_on_submit=True):
            body = st.text_area(t("m.input"), value=t("l.msg_placeholder"), height=110,
                                max_chars=M.MAX_LEN)
            send = st.form_submit_button(f"➤ {t('m.send')}", type="primary",
                                         use_container_width=True)
        if send:
            try:
                conv_id = M.start(user, compose, body)
            except M.MessagingError as e:
                st.error(t(e.key, n=M.MAX_LEN))
            else:
                st.session_state["active_conv"] = conv_id
                st.session_state.pop("compose_listing", None)
                st.rerun()
        if st.button(t("r.cancel")):
            st.session_state.pop("compose_listing", None)
            st.rerun()

    elif conv is None:
        st.info(t("m.pick"))

    else:
        _header(conv["listing_title"], conv["other_name"], conv["other_verified"],
                conv.get("other_type"), conv["listing_id"], conv["listing_status"])
        st.write("")
        _thread(conv["id"], conv["other_name"])
        st.caption(f"🔄 {t('m.auto_refresh')}")

        with st.form("msg_form", clear_on_submit=True):
            body = st.text_area(t("m.input"), key="msg_body", height=90, max_chars=M.MAX_LEN)
            send = st.form_submit_button(f"➤ {t('m.send')}", type="primary",
                                         use_container_width=True)
        if send:
            try:
                M.send(user["id"], conv["id"], body)
            except M.MessagingError as e:
                st.error(t(e.key, n=M.MAX_LEN))
            else:
                st.rerun()

    st.write("")
    ui.alert(t("m.warning"))
