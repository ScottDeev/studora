import pytest

from app.core.firebase import check_firestore
from tests.fakes import MissingDatabase


def test_a_missing_database_stops_startup_with_a_clear_message():
    with pytest.raises(RuntimeError, match="No Firestore database in project demo-missing"):
        check_firestore(MissingDatabase())


@pytest.mark.integration
def test_a_reachable_database_passes(firestore_client):
    check_firestore(firestore_client)