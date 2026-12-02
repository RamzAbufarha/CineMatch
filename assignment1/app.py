import re
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template, request
from requests.exceptions import RequestException

from api.tmdb import get_genres
from recommend import MAX_TIME, recommend_movies

load_dotenv(Path(__file__).with_name(".env"), override=False)

app = Flask(__name__)

MIN_TIME = 45
PARTICIPANT_ROWS = range(1, 6)
PROVIDER_ERRORS = (RequestException, ValueError, RuntimeError)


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


@app.route("/", methods=["GET", "POST"])
def index():
    rows = [
        {
            field: request.form.get(f"{field}_{number}", "")
            for field in ("name", "first", "second")
        }
        for number in PARTICIPANT_ROWS
    ]
    submitted = request.method == "POST"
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

    return render_template(
        "index.html", rows=rows, time_limit=time_limit, min_time=MIN_TIME,
        max_time=MAX_TIME, genres=genres, genre_ids=genre_ids, errors=errors,
        result=result, search_error=search_error, participant_count=len(participants),
        submitted=submitted,
    ), status
