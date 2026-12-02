
import os
import requests

BASE_URL = "https://api.themoviedb.org/3"
IMAGE_URL = "https://image.tmdb.org/t/p/w500"


def tmdb_request(endpoint, params=None):
    token = os.getenv("TMDB_TOKEN")

    if not token:
        raise ValueError("TMDB access token is missing.")

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json"
    }

    response = requests.get(
        BASE_URL + endpoint,
        headers=headers,
        params=params,
        timeout=15
    )

    if response.status_code == 401:
        raise ValueError("Invalid TMDB access token.")

    if response.status_code == 429:
        raise RuntimeError("Too many TMDB requests.")

    response.raise_for_status()

    return response.json()


def get_genres():
    data = tmdb_request(
        "/genre/movie/list",
        {"language": "en-US"}
    )

    return data.get("genres", [])


def discover_movies(genre_ids, min_minutes, max_minutes, page=1):
    params = {
        "language": "en-US",
        "include_adult": "false",
        "include_video": "false",
        "sort_by": "popularity.desc",
        "with_genres": "|".join(map(str, genre_ids)),
        "with_runtime.gte": min_minutes,
        "with_runtime.lte": max_minutes,
        "page": page
    }

    data = tmdb_request("/discover/movie", params)

    return {
        "movies": data.get("results", []),
        "totalPages": data.get("total_pages", 0)
    }


def get_poster_url(poster_path):
    if not poster_path:
        return None

    return IMAGE_URL + poster_path


def get_movie_details(movie_id):
    data = tmdb_request(
        f"/movie/{movie_id}",
        {
            "language": "en-US",
            "append_to_response": "external_ids"
        }
    )

    genres = data.get("genres", [])

    imdb_id = (
        (data.get("external_ids") or {}).get("imdb_id")
        or data.get("imdb_id")
    )

    return {
        "id": data.get("id"),
        "imdbId": imdb_id,
        "title": data.get("title"),
        "runtime": data.get("runtime"),
        "overview": data.get("overview"),
        "genres": genres,
        "genreIds": [genre["id"] for genre in genres],
        "posterUrl": get_poster_url(data.get("poster_path")),
        "tmdbRating": data.get("vote_average"),
        "releaseDate": data.get("release_date")
    }
