import re
from collections import OrderedDict
from threading import Lock
from time import monotonic
from urllib.parse import parse_qs, unquote, urlsplit

from requests.exceptions import RequestException

from api.tmdb import tmdb_request

LOOKUP_ERRORS = (RequestException, ValueError, RuntimeError)
OFFER_GROUPS = (
    ("flatrate", "Subscription"), ("free", "Free"), ("ads", "Free with ads"),
    ("rent", "Rent"), ("buy", "Buy"),
)
PROVIDER_WEBSITES = {"Netflix": "https://www.netflix.com/"}


class ViewingCache:
    def __init__(self, capacity=128, ttl_seconds=15 * 60):
        self.capacity = capacity
        self.ttl_seconds = ttl_seconds
        self.entries = OrderedDict()
        self.lock = Lock()

    def get(self, key, load):
        with self.lock:
            entry = self.entries.get(key)
            if entry is not None and entry[0] > monotonic():
                self.entries.move_to_end(key)
                return entry[1]

        value = load()
        with self.lock:
            self.entries[key] = (monotonic() + self.ttl_seconds, value)
            self.entries.move_to_end(key)
            if len(self.entries) > self.capacity:
                self.entries.popitem(last=False)
        return value

    def last_value(self, key):
        with self.lock:
            entry = self.entries.get(key)
            return entry[1] if entry is not None else None


country_cache = ViewingCache(capacity=1)
movie_cache = ViewingCache()


def load_countries():
    response = tmdb_request("/watch/providers/regions", {"language": "en-US"})
    regions = response.get("results") if isinstance(response, dict) else None
    if not isinstance(regions, list):
        raise ValueError("Invalid watch provider regions response")
    countries = {}
    for region in regions:
        if isinstance(region, dict):
            code, name = region.get("iso_3166_1"), region.get("english_name")
            if isinstance(code, str) and re.fullmatch(r"[A-Z]{2}", code) and isinstance(name, str) and name.strip():
                countries[code] = name
    if not countries:
        raise ValueError("No watch provider regions returned")
    return dict(sorted(countries.items(), key=lambda country: country[1].casefold()))


def load_movie_providers(movie_id):
    response = tmdb_request(f"/movie/{movie_id}/watch/providers")
    results = response.get("results") if isinstance(response, dict) else None
    if not isinstance(results, dict) or any(
        not isinstance(offers, dict) or any(
            group in offers and not isinstance(offers[group], list) for group, _ in OFFER_GROUPS
        ) for offers in results.values()
    ):
        raise ValueError("Invalid movie watch providers response")
    return results


def watching_link(link, movie_id, country):
    if not isinstance(link, str) or re.search(r"[\s\\\x00-\x1f\x7f]", link):
        return None
    try:
        url = urlsplit(link)
    except ValueError:
        return None
    if (
        url.scheme == "https"
        and url.netloc.lower() in {"www.themoviedb.org", "themoviedb.org"}
        and re.fullmatch(rf"/movie/{movie_id}(?:-[\w-]+)?/watch/?", unquote(url.path))
        and parse_qs(url.query, keep_blank_values=True) == {"locale": [country]}
        and not url.fragment
    ):
        return link
    return None


def movie_options(movie_id, country):
    try:
        offers = movie_cache.get(movie_id, lambda: load_movie_providers(movie_id)).get(country, {})
    except LOOKUP_ERRORS:
        return None

    groups = {}
    for kind, label in OFFER_GROUPS:
        providers = []
        for provider in offers.get(kind, []):
            name = provider.get("provider_name") if isinstance(provider, dict) else None
            if not isinstance(name, str) or not name.strip():
                continue
            path = provider.get("logo_path")
            logo = (
                "https://image.tmdb.org/t/p/w92" + path
                if isinstance(path, str) and re.fullmatch(r"/[\w-]+\.[a-zA-Z0-9]+", path) else None
            )
            providers.append({"name": name, "logo": logo, "website": PROVIDER_WEBSITES.get(name)})
        if providers:
            groups[label] = providers
    return {"groups": groups, "link": watching_link(offers.get("link"), movie_id, country)}


def viewing_countries(*, cached_only=False):
    if cached_only:
        return country_cache.last_value("regions") or {}
    try:
        return country_cache.get("regions", load_countries)
    except LOOKUP_ERRORS:
        return {}
