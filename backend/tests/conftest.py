"""Fixtures shared by every test folder."""
import os

# LiteLLM loads the nearest .env into the process environment when it's imported (its "DEV" mode). That would
# put the settings in backend/.env (lowered limits, models, keys) into every test. "PRODUCTION" turns it off;
# it must be set before anything imports litellm, which is why it sits above every other import.
os.environ["LITELLM_MODE"] = "PRODUCTION"

import socket
import urllib.request

import pytest
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import Client

EMULATOR_HOST = os.environ.get("FIRESTORE_EMULATOR_HOST", "127.0.0.1:8085")
EMULATOR_PROJECT = "demo-studora"     # "demo-" projects can only ever reach the emulator, never real Firebase


def emulator_running() -> bool:
    host, port = EMULATOR_HOST.rsplit(":", 1)
    try:
        with socket.create_connection((host, int(port)), timeout=0.5):
            return True
    except OSError:
        return False


@pytest.fixture
def firestore_client(monkeypatch):
    """A client for an empty emulator database; skips the test when the emulator isn't running."""
    if not emulator_running():
        pytest.skip(f"Firestore emulator not running on {EMULATOR_HOST}")
    monkeypatch.setenv("FIRESTORE_EMULATOR_HOST", EMULATOR_HOST)   # must be set before the client is created
    clear = urllib.request.Request(
        f"http://{EMULATOR_HOST}/emulator/v1/projects/{EMULATOR_PROJECT}/databases/(default)/documents",
        method="DELETE",
    )
    urllib.request.urlopen(clear, timeout=5).close()
    return Client(project=EMULATOR_PROJECT, credentials=AnonymousCredentials())