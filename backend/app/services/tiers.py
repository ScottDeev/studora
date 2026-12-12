"""Changing a user's plan. Only an admin does this, from a trusted machine (spec §4.2): there is no endpoint for it,
so no client can ever reach it."""
from collections.abc import Callable
from dataclasses import dataclass

from app.repositories.users import Tier, UserRepository

EmailLookup = Callable[[str], str | None]       # an email address to its Firebase uid, or None if nobody has it


class UnknownUser(ValueError):
    """No account has this email address."""


@dataclass(frozen=True)
class TierChange:
    user_id: str
    before: Tier
    after: Tier

    @property
    def changed(self) -> bool:
        return self.before != self.after


def resolve_user(identifier: str, lookup_email: EmailLookup) -> str:
    """A uid from an email address or a uid. Anything with an @ is treated as an email address."""
    identifier = identifier.strip()
    if "@" not in identifier:
        return identifier
    user_id = lookup_email(identifier)
    if user_id is None:
        raise UnknownUser(f"No Studora account uses {identifier}.")
    return user_id


def change_tier(identifier: str, tier: Tier, users: UserRepository, lookup_email: EmailLookup) -> TierChange:
    """Put a user on a tier and say what it was before. Setting the tier they already have changes nothing."""
    user_id = resolve_user(identifier, lookup_email)
    before = users.tier(user_id)
    if before != tier:
        users.set_tier(user_id, tier)
    return TierChange(user_id=user_id, before=before, after=tier)
