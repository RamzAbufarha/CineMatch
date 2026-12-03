from dataclasses import dataclass, field
from secrets import token_urlsafe
from threading import Lock
from time import monotonic


@dataclass
class ActiveSearch:
    participants: list[dict]
    original_minutes: int
    minutes: int
    result: dict
    genres: list[dict]
    viewing_country: str | None = None
    viewing_movies: dict = field(default_factory=dict, init=False)
    search_token: str = field(default_factory=lambda: token_urlsafe(32), init=False)
    offer_id: str | None = field(init=False)
    accepting: bool = field(default=False, init=False)

    def __post_init__(self):
        self.offer_id = token_urlsafe(32) if self.result["extension"] else None


class SearchStore:
    def __init__(self, capacity=128, ttl_seconds=30 * 60):
        self._capacity = capacity
        self._ttl = ttl_seconds
        self._entries = {}
        self._lock = Lock()

    def _get(self, session_id):
        entry = self._entries.get(session_id)
        if entry is None:
            return None
        expires_at, search = entry
        if expires_at <= monotonic():
            del self._entries[session_id]
            return None
        return search

    def _save(self, session_id, search):
        now = monotonic()
        for key, (expires_at, _) in list(self._entries.items()):
            if expires_at <= now:
                del self._entries[key]
        self._entries.pop(session_id, None)
        if len(self._entries) >= self._capacity:
            del self._entries[next(iter(self._entries))]
        self._entries[session_id] = (now + self._ttl, search)

    def get(self, session_id):
        with self._lock:
            return self._get(session_id)

    def save(self, session_id, search):
        with self._lock:
            self._save(session_id, search)

    def set_viewing_country(self, session_id, search, country):
        with self._lock:
            if self._get(session_id) is not search:
                return False
            if search.viewing_country != country:
                search.viewing_country = country
                search.viewing_movies = {}
            return True

    def viewing_snapshot(self, search):
        with self._lock:
            return search.viewing_country, search.viewing_movies

    def save_viewing_movies(self, session_id, search, country, previous, movies):
        with self._lock:
            if (self._get(session_id) is not search or search.viewing_country != country
                    or search.viewing_movies is not previous):
                return False
            search.viewing_movies = movies
            return True

    def claim(self, session_id, offer_id):
        with self._lock:
            search = self._get(session_id)
            if search is None or not offer_id or search.offer_id != offer_id or search.accepting:
                return None
            search.accepting = True
            return search

    def finish(self, session_id, search, replacement):
        # The provider call runs outside the lock. A newer search may have replaced this one.
        with self._lock:
            if self._get(session_id) is not search:
                return False
            if replacement is None:
                search.accepting = False
            else:
                replacement.viewing_country = search.viewing_country
                self._save(session_id, replacement)
            return True
