
import os
import requests

BASE_URL = "https://api.watchmode.com/v1"

sources_cache = {}


def empty_sources(status):
    return {
        "providers": [],
        "status": status
    }


def get_streaming_sources(imdb_id, region="US"):
    if not imdb_id:
        return empty_sources("missing_id")

    api_key = os.getenv("WATCHMODE_API_KEY")

    if not api_key:
        return empty_sources("missing_key")

    cache_key = (imdb_id, region)

    if cache_key in sources_cache:
        return sources_cache[cache_key]

    url = f"{BASE_URL}/title/{imdb_id}/sources/"

    params = {
        "regions": region
    }

    headers = {
        "X-API-Key": api_key,
        "Accept": "application/json"
    }

    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=15
        )

        if not response.ok:
            return empty_sources(
                f"http_error_{response.status_code}"
            )

        data = response.json()

        if not isinstance(data, list):
            return empty_sources("invalid_response")

        providers = {}

        for source in data:
            if (
                source.get("region") == region
                and source.get("name")
            ):
                provider = {
                    "id": source.get("source_id"),
                    "name": source.get("name"),
                    "type": source.get("type"),
                    "region": source.get("region"),
                    "price": source.get("price"),
                    "url": source.get("web_url")
                }

                key = (
                    provider["id"],
                    provider["type"]
                )

                providers[key] = provider

        result = {
            "providers": list(providers.values()),
            "status": "ok" if providers else "unavailable"
        }

        sources_cache[cache_key] = result

        return result

    except requests.exceptions.Timeout:
        return empty_sources("timeout")

    except requests.exceptions.JSONDecodeError:
        return empty_sources("invalid_json")

    except requests.exceptions.RequestException:
        return empty_sources("network_error")


def clear_sources_cache():
    sources_cache.clear()
