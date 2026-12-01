"""Offre Premium — PROTOTYPE : le paiement est entièrement simulé.

Aucun paiement réel, aucune donnée bancaire n'est demandée ni stockée : « s'abonner »
enregistre seulement l'offre choisie sur le compte (`premium_plan`, `premium_since`).
Chaque offre est réservée à un type de compte :

- Étudiant Premium     : navigation sans publicité (comptes étudiants) ;
- Propriétaire Premium : sans publicité + annonces mises en avant (comptes propriétaires).
"""

from __future__ import annotations

from . import db

# clé de l'offre -> (type de compte concerné, prix mensuel FICTIF en DH)
PLANS = {
    "etudiant": {"account_type": "etudiant", "price_mad": 29},
    "proprietaire": {"account_type": "proprietaire", "price_mad": 99},
}


class PremiumError(PermissionError):
    """Action refusée. `key` est une clé i18n."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def plan_for(user: dict | None) -> str | None:
    """L'offre proposée à ce compte, selon son type : étudiant ou propriétaire."""
    return next((plan for plan, p in PLANS.items()
                 if p["account_type"] == (user or {}).get("account_type")), None)


def plan_of(user: dict | None) -> str | None:
    plan = (user or {}).get("premium_plan")
    return plan if plan in PLANS else None


def is_premium(user: dict | None) -> bool:
    return plan_of(user) is not None


def show_ads(user: dict | None) -> bool:
    """Les publicités s'affichent pour les visiteurs et les comptes gratuits."""
    return not is_premium(user)


def can_feature(user: dict | None) -> bool:
    """Seul un propriétaire Premium peut mettre ses annonces en avant."""
    return plan_of(user) == "proprietaire"


def plan_error(user: dict | None, plan: str) -> str | None:
    """Pourquoi `user` ne peut pas souscrire `plan` (clé i18n), ou None."""
    if not user:
        return "pm.err_login"
    if plan not in PLANS:
        return "pm.err_plan"
    if user.get("account_type") != PLANS[plan]["account_type"]:
        return "pm.err_wrong_type_" + plan
    if is_premium(user):
        return "pm.err_already"
    return None


def subscribe(user: dict | None, plan: str) -> None:
    """Abonnement SIMULÉ : enregistre l'offre sur le compte, sans aucun paiement."""
    error = plan_error(user, plan)
    if error:
        raise PremiumError(error)
    conn = db.get_conn()
    conn.execute("UPDATE users SET premium_plan = ?, premium_since = ? WHERE id = ?",
                 (plan, db.now(), user["id"]))
    conn.commit()


def cancel(user: dict | None) -> None:
    """Annule l'abonnement : les publicités reviennent et les annonces perdent leur mise en avant
    (leur option « en avant » est conservée et se réactive si le propriétaire se réabonne)."""
    if not user:
        raise PremiumError("pm.err_login")
    conn = db.get_conn()
    conn.execute("UPDATE users SET premium_plan = NULL, premium_since = NULL WHERE id = ?",
                 (user["id"],))
    conn.commit()
