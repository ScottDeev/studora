"""Sign in a Firebase test user and copy their ID token to the clipboard, to try the API with real auth in /docs.

Development only: the frontend gets tokens from the Firebase client SDK. A token is a credential for about an hour,
so it goes to the clipboard, never the screen.
"""
import argparse
import getpass
import json
import subprocess
import urllib.error
import urllib.request

from app.core.config import get_settings

SIGN_IN_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={key}"


def sign_in(email: str, password: str, api_key: str) -> dict:
    """Firebase Auth's REST sign-in: the same call the client SDK makes for email and password."""
    body = json.dumps({"email": email, "password": password, "returnSecureToken": True}).encode()
    request = urllib.request.Request(SIGN_IN_URL.format(key=api_key), data=body,
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        reason = json.load(error).get("error", {}).get("message", "unknown error")
        raise SystemExit(f"Sign-in failed: {reason}") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email", help="a test user created in the Firebase console")
    args = parser.parse_args()

    api_key = get_settings().firebase_web_api_key
    if api_key is None:
        raise SystemExit("Set FIREBASE_WEB_API_KEY in backend/.env first")
    result = sign_in(args.email, getpass.getpass("Password: "), api_key.get_secret_value())
    subprocess.run(["pbcopy"], input=result["idToken"].encode(), check=True)
    print(f"Signed in as uid {result['localId']}. ID token copied to the clipboard; it expires in "
          f"{int(result['expiresIn']) // 60} minutes.")