"""How many times each user has done each limited action, per UTC day.

A counter per user and day, not a query over the `usage` records: checking an allowance is then one read,
and taking one is a single transaction, so two requests at once can't both take the last one.
"""
import random
import threading
import time
from datetime import date
from functools import lru_cache
from typing import Protocol

from google.cloud import firestore
from google.cloud.firestore import Client

from app.core.config import get_settings
from app.core.entitlements import ACTIONS, Action
from app.core.firebase import get_firestore

TRANSACTION_ATTEMPTS = 10   # per round: requests that land together retry against each other
ROUNDS = 3                  # then wait a moment and try again, so a burst spreads out instead of colliding


class UsageCounterRepository(Protocol):
    def take(self, user_id: str, day: date, action: Action, limit: int) -> bool: ...

    def give_back(self, user_id: str, day: date, action: Action) -> None: ...

    def counts(self, user_id: str, day: date) -> dict[Action, int]: ...


class InMemoryUsageCounterRepository:
    """Counters in a dict, behind a lock so concurrent requests can't both take the last one."""

    def __init__(self):
        self.counters: dict[tuple[str, date], dict[Action, int]] = {}
        self.lock = threading.Lock()

    def _counter(self, user_id: str, day: date) -> dict[Action, int]:
        return self.counters.setdefault((user_id, day), dict.fromkeys(ACTIONS, 0))

    def take(self, user_id: str, day: date, action: Action, limit: int) -> bool:
        """Count one more, if that stays within the limit. False, and nothing counted, if it wouldn't."""
        with self.lock:
            counter = self._counter(user_id, day)
            if counter[action] >= limit:
                return False
            counter[action] += 1
            return True

    def give_back(self, user_id: str, day: date, action: Action) -> None:
        """Undo a take whose work failed on our side, so the user isn't charged for it."""
        with self.lock:
            counter = self._counter(user_id, day)
            counter[action] = max(0, counter[action] - 1)

    def counts(self, user_id: str, day: date) -> dict[Action, int]:
        with self.lock:
            return dict(self._counter(user_id, day))


@firestore.transactional
def _take_in(transaction, reference, user_id: str, day: date, action: Action, limit: int) -> bool:
    """Read the count and add one in one transaction: Firestore retries it if another request got there first."""
    snapshot = reference.get(transaction=transaction)
    used = (snapshot.to_dict() or {}).get(action, 0) if snapshot.exists else 0
    if used >= limit:
        return False
    transaction.set(reference, {"userId": user_id, "day": day.isoformat(), action: used + 1}, merge=True)
    return True


class FirestoreUsageCounterRepository:
    """One document per user and day in `usageCounters`: {userId, day, chat, study, upload}."""

    def __init__(self, client: Client):
        self.client = client
        self.counters = client.collection("usageCounters")

    def _reference(self, user_id: str, day: date):
        return self.counters.document(f"{user_id}_{day.isoformat()}")   # the day's fixed length keeps ids unique

    def take(self, user_id: str, day: date, action: Action, limit: int) -> bool:
        """Count one more within the limit, in a transaction. Simultaneous requests for one user retry against
        each other; if they still collide after a round, wait a random moment so they don't collide again."""
        for round_number in range(1, ROUNDS + 1):
            transaction = self.client.transaction(max_attempts=TRANSACTION_ATTEMPTS)
            try:
                return _take_in(transaction, self._reference(user_id, day), user_id, day, action, limit)
            except ValueError:                 # the library's "failed to commit after max_attempts"
                if round_number == ROUNDS:
                    raise
                time.sleep(random.uniform(0.05, 0.25) * round_number)
        raise AssertionError("unreachable")

    def give_back(self, user_id: str, day: date, action: Action) -> None:
        self._reference(user_id, day).update({action: firestore.Increment(-1)})

    def counts(self, user_id: str, day: date) -> dict[Action, int]:
        snapshot = self._reference(user_id, day).get()
        fields = (snapshot.to_dict() or {}) if snapshot.exists else {}
        return {action: fields.get(action, 0) for action in ACTIONS}


@lru_cache
def get_usage_counter_repository() -> UsageCounterRepository:
    """Firestore, or memory (DATA_BACKEND), like every other repository."""
    if get_settings().data_backend == "firestore":
        return FirestoreUsageCounterRepository(get_firestore())
    return InMemoryUsageCounterRepository()
