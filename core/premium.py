"""Offres Premium — PROTOTYPE : le paiement est entièrement simulé.

Aucun paiement réel, aucune donnée bancaire n'est demandée ni stockée : « s'abonner »
enregistre seulement l'offre choisie sur le compte (`premium_plan`, `premium_since`).

Deux offres par profil (étudiant ou propriétaire), l'utilisateur ne voit que celles de son profil :

- « essentiel » : navigation sans publicité (25 DH / mois, étudiants et propriétaires) ;
- « plus »      : sans publicité + mise en avant des annonces (50 DH / mois pour un étudiant,
                  qui met en avant ses annonces de colocation ; 99 DH / mois pour un propriétaire,
                  qui met en avant ses annonces de logement).
"""

from __future__ import annotations

from . import db

TIERS = ("essentiel", "plus")

# type de compte -> offre -> prix mensuel FICTIF en DH
PRICES = {
    "etudiant": {"essentiel": 25, "plus": 50},
    "proprietaire": {"essentiel": 25, "plus": 99},
}


class PremiumError(PermissionError):
    """Action refusée. `key` est une clé i18n."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def offers_for(account_type: str | None) -> dict[str, int]:
    """Offres {nom: prix} proposées à ce type de compte ({} : aucune)."""
    return dict(PRICES.get(account_type or "", {}))


def price(account_type: str | None, plan: str) -> int:
    return PRICES[account_type][plan]


def plan_of(user: dict | None) -> str | None:
    """Offre actuellement souscrite par ce compte ('essentiel' | 'plus') ou None."""
    plan = (user or {}).get("premium_plan")
    return plan if plan in TIERS else None


def is_premium(user: dict | None) -> bool:
    return plan_of(user) is not None


def show_ads(user: dict | None) -> bool:
    """Les publicités s'affichent pour les visiteurs et les comptes gratuits ;
    Essentiel comme Plus les suppriment toutes."""
    return not is_premium(user)


def can_feature(user: dict | None) -> bool:
    """Seule l'offre Plus (étudiant ou propriétaire) permet de mettre ses annonces en avant."""
    return plan_of(user) == "plus"


def plan_error(user: dict | None, plan: str) -> str | None:
    """Pourquoi `user` ne peut pas souscrire `plan` (clé i18n), ou None."""
    if not user:
        return "pm.err_login"
    if plan not in TIERS:
        return "pm.err_plan"
    if user.get("account_type") not in PRICES:
        return "pm.err_no_offer"
    if plan_of(user) == plan:
        return "pm.err_already"
    return None


def subscribe(user: dict | None, plan: str) -> None:
    """Abonnement SIMULÉ (ou changement d'offre) : enregistre l'offre sur le compte, sans paiement."""
    error = plan_error(user, plan)
    if error:
        raise PremiumError(error)
    conn = db.get_conn()
    conn.execute("UPDATE users SET premium_plan = ?, premium_since = ? WHERE id = ?",
                 (plan, db.now(), user["id"]))
    conn.commit()


def cancel(user: dict | None) -> None:
    """Annule l'abonnement : les publicités reviennent et les annonces perdent leur mise en avant
    (leur option « en avant » est conservée et se réactive si l'utilisateur reprend l'offre Plus)."""
    if not user:
        raise PremiumError("pm.err_login")
    conn = db.get_conn()
    conn.execute("UPDATE users SET premium_plan = NULL, premium_since = NULL WHERE id = ?",
                 (user["id"],))
    conn.commit()
