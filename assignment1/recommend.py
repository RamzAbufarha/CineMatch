
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
import math
import requests

from api.tmdb import discover_movies, get_movie_details
from api.omdb import get_ratings
from api.watchmode import get_streaming_sources

MAX_PAGES = 2
MAX_CANDIDATES = 12
MAX_PICKS = 3
MAX_EXTENSION = 15
MAX_TIME = 240
CONCURRENCY = 3


def validate_input(participants, max_minutes):
    if not isinstance(participants, list):
        raise ValueError("Invalid participants.")

    if not 1 <= len(participants) <= 5:
        raise ValueError("Enter between 1 and 5 participants.")

    if type(max_minutes) is not int:
        raise ValueError("Time must be a whole number.")

    if not 45 <= max_minutes <= MAX_TIME:
        raise ValueError("Time must be between 45 and 240 minutes.")

    for person in participants:
        if not isinstance(person, dict):
            raise ValueError("Invalid participant.")

        genre_ids = person.get("genreIds", [])

        if (
            not isinstance(genre_ids, list)
            or not 1 <= len(genre_ids) <= 2
            or not all(
                type(genre_id) is int and genre_id > 0
                for genre_id in genre_ids
            )
            or len(set(genre_ids)) != len(genre_ids)
        ):
            raise ValueError(
                "Each person must select one or two different genres."
            )


def calculate_coverage(movie_genres, participants):
    return sum(
        1
        for person in participants
        if any(
            genre_id in movie_genres
            for genre_id in person["genreIds"]
        )
    )


def get_matched_people(movie, participants):
    matched_people = []

    for person in participants:
        matching_genres = [
            genre["name"]
            for genre in movie["genres"]
            if genre["id"] in person["genreIds"]
        ]

        if matching_genres:
            matched_people.append({
                "id": person.get("id"),
                "name": person.get("name", "Participant"),
                "genres": matching_genres
            })

    return matched_people


def is_eligible(movie, min_minutes, max_minutes):
    runtime = movie.get("runtime")

    return (
        type(runtime) is int
        and runtime > 0
        and min_minutes <= runtime <= max_minutes
    )


def tmdb_sort_key(movie):
    return (
        -movie["coverage"],
        -(movie.get("tmdbRating") or 0),
        movie["id"]
    )


def get_selected_genres(participants):
    return sorted({
        genre_id
        for person in participants
        for genre_id in person["genreIds"]
    })


def search_window(
    participants,
    min_minutes,
    max_minutes,
    details_cache,
    warnings,
    forced_movie_id=None
):
    genre_ids = get_selected_genres(participants)
    unique_movies = {}
    incomplete = False

    for page in range(1, MAX_PAGES + 1):
        data = discover_movies(
            genre_ids,
            min_minutes,
            max_minutes,
            page
        )

        for movie in data["movies"]:
            movie_id = movie["id"]

            unique_movies[movie_id] = {
                "id": movie_id,
                "coverage": calculate_coverage(
                    movie.get("genre_ids", []),
                    participants
                ),
                "tmdbRating": movie.get("vote_average")
            }

        if page >= data["totalPages"]:
            break

    candidates = sorted(
        [
            movie
            for movie in unique_movies.values()
            if movie["coverage"] > 0
        ],
        key=tmdb_sort_key
    )[:MAX_CANDIDATES]

    if (
        forced_movie_id is not None
        and not any(
            movie["id"] == forced_movie_id
            for movie in candidates
        )
    ):
        if len(candidates) >= MAX_CANDIDATES:
            candidates.pop()

        candidates.append({
            "id": forced_movie_id
        })

    verified_movies = []

    def verify_movie(candidate):
        movie_id = candidate["id"]

        try:
            movie = details_cache.get(movie_id)

            if movie is None:
                movie = get_movie_details(movie_id)

            return movie_id, movie, None

        except (
            requests.exceptions.RequestException,
            ValueError,
            RuntimeError
        ):
            return movie_id, None, "verification_failed"

    with ThreadPoolExecutor(
        max_workers=CONCURRENCY
    ) as executor:
        results = list(
            executor.map(verify_movie, candidates)
        )

    for movie_id, movie, error in results:
        if error:
            incomplete = True

            warnings.append(
                f"Could not verify movie {movie_id}."
            )

            continue

        details_cache[movie_id] = movie

        if not is_eligible(
            movie,
            min_minutes,
            max_minutes
        ):
            continue

        coverage = calculate_coverage(
            movie["genreIds"],
            participants
        )

        if coverage == 0:
            continue

        verified_movies.append({
            **movie,
            "coverage": coverage,
            "matchedPeople": get_matched_people(
                movie,
                participants
            )
        })

    verified_movies.sort(key=tmdb_sort_key)

    return {
        "movies": verified_movies,
        "incomplete": incomplete
    }


def valid_imdb_rating(movie):
    rating = movie.get("ratings", {}).get("imdbRating")

    return (
        type(rating) in (int, float)
        and math.isfinite(rating)
        and 0 <= rating <= 10
    )


def rank_finalists(finalists):
    groups = defaultdict(list)

    for movie in finalists:
        groups[movie["coverage"]].append(movie)

    ranked_movies = []

    for coverage in sorted(groups, reverse=True):
        group = groups[coverage]

        use_imdb = all(
            valid_imdb_rating(movie)
            for movie in group
        )

        if use_imdb:
            group.sort(
                key=lambda movie: (
                    -movie["ratings"]["imdbRating"],
                    -(movie.get("tmdbRating") or 0),
                    movie["id"]
                )
            )

        else:
            group.sort(key=tmdb_sort_key)

        ranked_movies.extend(group)

    return ranked_movies


def choose_extension(
    movies,
    max_minutes,
    best_coverage
):
    new_limit = min(
        max_minutes + MAX_EXTENSION,
        MAX_TIME
    )

    improved_movies = [
        movie
        for movie in movies
        if (
            movie["coverage"] > best_coverage
            and is_eligible(
                movie,
                max_minutes + 1,
                new_limit
            )
        )
    ]

    if not improved_movies:
        return None

    improved_movies.sort(
        key=lambda movie: (
            movie["runtime"] - max_minutes,
            -movie["coverage"],
            -(movie.get("tmdbRating") or 0),
            movie["id"]
        )
    )

    best_movie = improved_movies[0]

    return {
        "extraMinutes": (
            best_movie["runtime"] - max_minutes
        ),
        "proposedMaxMinutes": best_movie["runtime"],
        "newCoverage": best_movie["coverage"],
        "movieId": best_movie["id"]
    }


def recommend_movies(
    participants,
    max_minutes,
    region="US",
    forced_movie_id=None
):
    validate_input(participants, max_minutes)

    warnings = []
    details_cache = {}

    current = search_window(
        participants,
        1,
        max_minutes,
        details_cache,
        warnings,
        forced_movie_id
    )

    finalists = current["movies"][:MAX_PICKS]

    def attach_ratings(movie):
        return {
            **movie,
            "ratings": get_ratings(
                movie.get("imdbId")
            )
        }

    with ThreadPoolExecutor(
        max_workers=CONCURRENCY
    ) as executor:
        rated_movies = list(
            executor.map(
                attach_ratings,
                finalists
            )
        )

    for movie in rated_movies:
        if movie["ratings"]["status"] != "ok":
            warnings.append(
                f"External ratings unavailable for {movie['title']}."
            )

    ranked_movies = rank_finalists(rated_movies)

    def attach_streaming(movie):
        streaming = get_streaming_sources(
            movie.get("imdbId"),
            region
        )

        return {
            **movie,
            "participantCount": len(participants),
            "minutesLeft": max_minutes - movie["runtime"],
            "streaming": streaming
        }

    with ThreadPoolExecutor(
        max_workers=CONCURRENCY
    ) as executor:
        picks = list(
            executor.map(
                attach_streaming,
                ranked_movies
            )
        )

    for movie in picks:
        if movie["streaming"]["status"] not in (
            "ok",
            "unavailable"
        ):
            warnings.append(
                f"Streaming lookup unavailable for {movie['title']}."
            )

    extension = None

    best_coverage = (
        picks[0]["coverage"]
        if picks
        else 0
    )

    if (
        best_coverage < len(participants)
        and max_minutes < MAX_TIME
        and (picks or not current["incomplete"])
    ):
        try:
            extended = search_window(
                participants,
                max_minutes + 1,
                min(
                    max_minutes + MAX_EXTENSION,
                    MAX_TIME
                ),
                details_cache,
                warnings
            )

            extension = choose_extension(
                extended["movies"],
                max_minutes,
                best_coverage
            )

            if extended["incomplete"]:
                warnings.append(
                    "The additional time search was incomplete."
                )

        except (
            requests.exceptions.RequestException,
            ValueError,
            RuntimeError
        ):
            warnings.append(
                "Could not check additional movie time."
            )

    if current["incomplete"]:
        status = "partial"

    elif picks:
        status = "ok"

    else:
        status = "no_results"

    return {
        "picks": picks,
        "extension": extension,
        "status": status,
        "warnings": list(dict.fromkeys(warnings))
    }
