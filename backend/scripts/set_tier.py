"""Move a user to the free or premium plan, or list premium users. For admins, run on a trusted machine.

    uv run python -m scripts.set_tier ada@uni.edu premium     # by email address
    uv run python -m scripts.set_tier 3hF9xQ...k2 free         # or by Firebase uid
    uv run python -m scripts.set_tier --list                   # everyone on premium

It writes to your real Firestore with the Admin SDK, so it needs DATA_BACKEND=firestore. The change applies from
the user's next request: the API reads the tier on every request, never from the token.
"""
import argparse
import sys

from firebase_admin import auth

from app.core.config import get_settings
from app.core.firebase import get_firebase_app
from app.repositories.users import get_user_repository
from app.services.tiers import UnknownUser, change_tier


def uid_for_email(email: str) -> str | None:
    """The Firebase Authentication account with this email address, if any."""
    try:
        return auth.get_user_by_email(email, app=get_firebase_app()).uid
    except auth.UserNotFoundError:
        return None


def email_for_uid(user_id: str) -> str:
    """For display only: the account's email address, or a note if the uid has no account."""
    try:
        return auth.get_user(user_id, app=get_firebase_app()).email or "(no email)"
    except auth.UserNotFoundError:
        return "(no Firebase account)"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("user", nargs="?", help="the user's email address or Firebase uid")
    parser.add_argument("tier", nargs="?", choices=["free", "premium"], help="the plan to put them on")
    parser.add_argument("--list", action="store_true", help="list everyone on premium instead")
    args = parser.parse_args()
    if not args.list and not (args.user and args.tier):
        parser.error("give a user and a tier, or --list")

    if get_settings().data_backend != "firestore":
        sys.exit("DATA_BACKEND isn't firestore: a change would only live in this script's memory. Nothing was done.")
    users = get_user_repository()

    if args.list:
        premium = users.with_tier("premium")
        print(f"{len(premium)} premium user{'' if len(premium) == 1 else 's'}")
        for profile in premium:
            print(f"  {email_for_uid(profile.id)}  {profile.id}  since {profile.updated_at:%Y-%m-%d %H:%M} UTC")
        return

    try:
        change = change_tier(args.user, args.tier, users, uid_for_email)
    except UnknownUser as error:
        sys.exit(str(error))
    if change.changed:
        print(f"{args.user} ({change.user_id}): {change.before} -> {change.after}. Applies from their next request.")
    else:
        print(f"{args.user} ({change.user_id}) is already on {change.after}. Nothing changed.")


if __name__ == "__main__":
    main()
