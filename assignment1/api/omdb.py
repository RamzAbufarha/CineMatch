
import os
import math
import requests

BASE_URL = "https://www.omdbapi.com/"

ratings_cache = {}


def empty_ratings(status):
    return {
        "imdbRating": None,
        "extraRatings": [],
        "status": status
    }


def normalize_rating(value):
    if value is None or isinstance(value, bool):
        return None

    if str(value).strip() in ("", "N/A"):
        return None

    try:
        rating = float(value)

        if not math.isfinite(rating):
            return None

        if 0 <= rating <= 10:
            return rating

        return None

    except (ValueError, TypeError):
        return None


def normalize_ratings(data):
    imdb_rating = normalize_rating(
        data.get("imdbRating")
    )

    extra_ratings = []

    for rating in data.get("Ratings") or []:
        source = rating.get("Source")
        value = rating.get("Value")

        if (
            isinstance(source, str)
            and source != "Internet Movie Database"
            and isinstance(value, str)
            and value.strip() not in ("", "N/A")
        ):
            extra_ratings.append({
                "source": source,
                "value": value
            })

    status = (
        "ok"
        if imdb_rating is not None or extra_ratings
        else "unavailable"
    )

    return {
        "imdbRating": imdb_rating,
        "extraRatings": extra_ratings,
        "status": status
    }


def get_ratings(imdb_id):
    if not imdb_id:
        return empty_ratings("missing_id")

    api_key = os.getenv("OMDB_API_KEY")

    if not api_key:
        return empty_ratings("missing_key")

    if imdb_id in ratings_cache:
        return ratings_cache[imdb_id]

    params = {
        "apikey": api_key,
        "i": imdb_id,
        "r": "json"
    }

    try:
        response = requests.get(
            BASE_URL,
            params=params,
            headers={
                "Accept": "application/json"
            },
            timeout=15
        )

        if not response.ok:
            return empty_ratings(
                f"http_error_{response.status_code}"
            )

        data = response.json()

        if not isinstance(data, dict):
            return empty_ratings("invalid_response")

        if data.get("Response") != "True":
            return empty_ratings("api_error")

        result = normalize_ratings(data)

        ratings_cache[imdb_id] = result

        return result

    except requests.exceptions.Timeout:
        return empty_ratings("timeout")

    except requests.exceptions.JSONDecodeError:
        return empty_ratings("invalid_json")

    except requests.exceptions.RequestException:
        return empty_ratings("network_error")


def clear_ratings_cache():
    ratings_cache.clear()
