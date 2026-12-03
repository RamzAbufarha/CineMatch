import os
import re
from dataclasses import replace
from pathlib import Path
from secrets import token_urlsafe

from dotenv import load_dotenv
from flask import Flask, render_template, request, session
from requests.exceptions import RequestException

from api.tmdb import get_genres
from recommend import MAX_EXTENSION, MAX_TIME, recommend_movies
from search_state import ActiveSearch, SearchStore
from viewing import movie_options, viewing_countries

load_dotenv(Path(__file__).with_name(".env"), override=False)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or None
active_searches = SearchStore()

MIN_TIME = 45
PARTICIPANT_ROWS = range(1, 6)
PROVIDER_ERRORS = (RequestException, ValueError, RuntimeError)
UNAVAILABLE_OFFER = "This time-extension offer is no longer available. Use the current offer or start a new search."
EXTENSIONS_NEED_KEY = "Set FLASK_SECRET_KEY in assignment1/.env to accept time extensions locally."
VIEWING_NEEDS_KEY = "Set FLASK_SECRET_KEY in assignment1/.env to choose a viewing country locally."
VIEWING_NEEDS_SEARCH = "Start a new search to choose a viewing country."
STALE_VIEWING_SEARCH = "The active search changed. Use its current viewing controls."
STALE_VIEWING_COUNTRY = "The viewing country changed. Retry lookups for the current country."


def validate_form(rows, time_limit, genre_ids):
    errors = []
    participants = []

    minutes = int(time_limit) if re.fullmatch(r"[0-9]{1,3}", time_limit) else 0
    if not MIN_TIME <= minutes <= MAX_TIME:
        errors.append(f"Enter a whole number from {MIN_TIME} to {MAX_TIME} minutes.")

    for number, row in zip(PARTICIPANT_ROWS, rows):
        name, first, second = row["name"].strip(), row["first"], row["second"]
        if number > 1 and not any((name, first, second)):
            continue

        selected = [genre for genre in (first, second) if genre]
        if not name or not first:
            errors.append(f"Enter a name and a first genre for participant {number}.")
        elif first == second:
            errors.append(f"Choose distinct genres for participant {number}.")
        elif any(genre not in genre_ids for genre in selected):
            errors.append(f"Choose a listed TMDB genre for participant {number}.")
        else:
            participants.append({
                "id": number,
                "name": name,
                "genreIds": [genre_ids[genre] for genre in selected],
            })

    return participants, minutes, errors


def form_rows(values):
    return [
        {
            field: values.get(f"{field}_{number}", "")
            for field in ("name", "first", "second")
        }
        for number in PARTICIPANT_ROWS
    ]


def render_search(rows, time_limit, genres, *, errors=(), result=None,
                  search_error=None, participant_count=0, offer_id=None, viewing=None, status=200):
    return render_template(
        "index.html", rows=rows, time_limit=time_limit, min_time=MIN_TIME,
        max_time=MAX_TIME, genres=genres, genre_ids={str(genre["id"]) for genre in genres},
        errors=errors, result=result, search_error=search_error,
        participant_count=participant_count, submitted=request.method == "POST",
        offer_id=offer_id, extension_config_message=None if app.secret_key else EXTENSIONS_NEED_KEY,
        viewing=viewing, viewing_config_message=None if app.secret_key else VIEWING_NEEDS_KEY,
    ), status


def render_active(search, *, search_error=None, status=200, countries=None, viewing_error=None,
                  cached_viewing=False):
    if search is None:
        return render_search(form_rows({}), "90", [], search_error=search_error, status=status)

    rows = form_rows({})
    for person in search.participants:
        genres = person["genreIds"]
        rows[person["id"] - 1] = {
            "name": person["name"],
            "first": str(genres[0]),
            "second": str(genres[1]) if len(genres) == 2 else "",
        }
    viewing = None
    picks = search.result["picks"]
    if picks:
        if countries is None:
            countries = viewing_countries(cached_only=cached_viewing)
        country, movies = active_searches.viewing_snapshot(search)
        if country in countries and not cached_viewing:
            updated = {movie["id"]: movie_options(movie["id"], country) for movie in picks}
            if active_searches.save_viewing_movies(session.get("search_id"), search, country, movies, updated):
                movies = updated
            else:
                country, movies = active_searches.viewing_snapshot(search)
        viewing = {
            "countries": countries, "country": country, "country_name": countries.get(country),
            "movies": movies, "search_token": search.search_token, "error": viewing_error,
        }
    return render_search(
        rows, str(search.minutes), search.genres, result=search.result, search_error=search_error,
        participant_count=len(search.participants), offer_id=search.offer_id, viewing=viewing, status=status,
    )


def valid_extension(search, offer):
    proposed = offer.get("proposedMaxMinutes")
    extra = offer.get("extraMinutes")
    coverage = offer.get("newCoverage")
    movie_id = offer.get("movieId")
    best_coverage = max((movie["coverage"] for movie in search.result["picks"]), default=0)
    return (
        type(proposed) is int
        and MIN_TIME <= search.minutes < proposed <= MAX_TIME
        and type(extra) is int
        and extra == proposed - search.minutes <= MAX_EXTENSION
        and type(coverage) is int
        and best_coverage < coverage <= len(search.participants)
        and type(movie_id) is int
        and movie_id > 0
    )


@app.route("/", methods=["GET", "POST"])
def index():
    submitted = request.method == "POST"
    session_id = session.get("search_id")
    if not submitted and session_id:
        search = active_searches.get(session_id)
        if search is not None:
            return render_active(search)

    rows = form_rows(request.form)
    time_limit = request.form.get("max_minutes", "") if submitted else "90"
    participants = []
    errors = []
    result = None
    search_error = None
    status = 200

    try:
        genres = get_genres() or []
    except PROVIDER_ERRORS:
        genres = []
    genre_ids = {str(genre["id"]): genre["id"] for genre in genres}

    if submitted:
        if not genres:
            status = 503
        else:
            participants, minutes, errors = validate_form(rows, time_limit, genre_ids)
            if errors:
                status = 400
            else:
                try:
                    result = recommend_movies(participants, minutes)
                except PROVIDER_ERRORS:
                    search_error = "The movie search is temporarily unavailable. Please try again."
                    status = 503
                else:
                    if result["status"] == "partial" and not result["picks"]:
                        search_error = "We couldn't verify any movies for this search. Please try again."
                        status = 503
                    elif app.secret_key:
                        if not session_id:
                            session_id = token_urlsafe(32)
                            session["search_id"] = session_id
                        search = ActiveSearch(participants, minutes, minutes, result, genres)
                        active_searches.save(session_id, search)
                        return render_active(search)

    return render_search(
        rows, time_limit, genres, errors=errors, result=result, search_error=search_error,
        participant_count=len(participants), status=status,
    )


def viewing_conflict(session_id, message):
    return render_active(active_searches.get(session_id), search_error=message,
                         status=409, cached_viewing=True)


@app.post("/viewing-country", defaults={"retry": False})
@app.post("/retry-viewing", defaults={"retry": True})
def update_viewing(retry):
    if not app.secret_key:
        return render_active(None, search_error=VIEWING_NEEDS_KEY, status=503)

    session_id = session.get("search_id")
    search = active_searches.get(session_id)
    if search is None or not search.result["picks"]:
        return viewing_conflict(session_id, VIEWING_NEEDS_SEARCH)
    if request.form.get("search_token") != search.search_token:
        return viewing_conflict(session_id, STALE_VIEWING_SEARCH)

    country = request.form.get("country")
    if retry:
        current_country, movies = active_searches.viewing_snapshot(search)
        if not current_country or country != current_country:
            return viewing_conflict(session_id, STALE_VIEWING_COUNTRY)
        if active_searches.get(session_id) is not search:
            return viewing_conflict(session_id, STALE_VIEWING_SEARCH)
        updated = {movie_id: movie_options(movie_id, country) if options is None else options
                   for movie_id, options in movies.items()}
        if not active_searches.save_viewing_movies(session_id, search, country, movies, updated):
            return viewing_conflict(session_id, "Viewing options changed. Use the current viewing controls.")
        return render_active(search, cached_viewing=True)

    countries = viewing_countries()
    if not countries:
        return render_active(search, countries=countries, status=503)
    if country not in countries:
        return render_active(search, countries=countries, status=400,
                             viewing_error="Choose a country from the supported list.", cached_viewing=True)
    if not active_searches.set_viewing_country(session_id, search, country):
        return viewing_conflict(session_id, STALE_VIEWING_SEARCH)
    return render_active(search, countries=countries)


@app.post("/accept-extension")
def accept_extension():
    if not app.secret_key:
        return render_active(None, search_error=EXTENSIONS_NEED_KEY, status=503)

    session_id = session.get("search_id")
    search = active_searches.claim(session_id, request.form.get("offer_id"))
    if search is None:
        return render_active(active_searches.get(session_id), search_error=UNAVAILABLE_OFFER, status=409)

    offer = search.result["extension"]
    replacement = None
    search_error = None
    status = 200
    try:
        if not valid_extension(search, offer):
            search_error = UNAVAILABLE_OFFER
            status = 409
        else:
            try:
                result = recommend_movies(
                    search.participants, offer["proposedMaxMinutes"], forced_movie_id=offer["movieId"],
                )
            except PROVIDER_ERRORS:
                search_error = "The extra-time search is temporarily unavailable. Your previous results are still shown. Please try again."
                status = 503
            else:
                if any(pick["coverage"] >= offer["newCoverage"] for pick in result["picks"]):
                    replacement = replace(search, minutes=offer["proposedMaxMinutes"], result=result)
                else:
                    message = (
                        "The extra-time search could not confirm the promised improvement."
                        if result["picks"] else "The extra-time search returned no verified movies."
                    )
                    search_error = f"{message} Your previous results are still shown. Please try again."
                    status = 503 if result["status"] == "partial" else 422
    finally:
        finished = active_searches.finish(session_id, search, replacement)

    if not finished:
        return render_active(active_searches.get(session_id), search_error=UNAVAILABLE_OFFER, status=409)
    return render_active(replacement or search, search_error=search_error, status=status)
