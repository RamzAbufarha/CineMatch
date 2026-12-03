# CineMatch · Assignment 1

CineMatch recommends up to three movies for a group of one to five people. Each person chooses one or two genres, and the group sets a time limit of 45–240 minutes. Results prioritize group coverage and use ratings to break ties. If more time could improve coverage, the group can accept an offer of up to 15 additional minutes. Where to Watch shows offers for the country selected by the group.

## Team

The names and handle below come from the repository history. Confirm the final roster and fill in the student IDs before submission.

| Name | Student ID |
| --- | --- |
| Anas Hijjawe | **[Fill in]** |
| Ramz Abufarha | **[Fill in]** |
| **[Fill in full name for `yaqenaltaweel-art`]** | **[Fill in]** |

## APIs and data credits

- **TMDB** supplies genres, discovery results, runtimes, posters, IMDb identifiers, and the watch-provider catalog. This product uses the TMDB API but is not endorsed or certified by TMDB. [TMDB API documentation](https://developer.themoviedb.org/docs/getting-started)
- **OMDb** supplies the IMDb rating and other external ratings when available. CineMatch uses the TMDB rating to break a coverage tie if any movie in that tie lacks a valid IMDb rating. [OMDb API documentation](https://www.omdbapi.com/)
- **JustWatch** supplies viewing availability through TMDB Watch Providers. Availability varies by country and can change. The app credits JustWatch beside the viewing controls. [TMDB Watch Providers documentation](https://developer.themoviedb.org/reference/movie-watch-providers)

## Windows setup

Tested on Windows with Python **3.12.14**. Run these commands in PowerShell from the repository root.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r assignment1\requirements.txt
Copy-Item assignment1\.env.example assignment1\.env
```

If Python is installed without the Windows launcher, use the path to your Python 3.12 executable for the first command. If `assignment1/.env` already exists, edit it directly and skip the copy command. Use the placeholders below as a guide when filling in the local file.

```dotenv
TMDB_TOKEN=<TMDB API Read Access Token>
OMDB_API_KEY=<OMDb API key>
FLASK_SECRET_KEY=<unique random secret for the local Flask session>
```

Keep the populated `.env` local. TMDB is required for real searches and provider data. OMDb is required to show IMDb ratings from OMDb. The Flask secret enables extension acceptance and viewing-country changes. Restart Flask after editing `.env`.

Run these commands from the repository root to start Flask in `assignment1`.

```powershell
Set-Location assignment1
..\.venv\Scripts\python.exe -m flask --app app run
```

Open `http://127.0.0.1:5000/`. A fresh environment built from commit `897dfa6` started with this command. With credentials unset, `/` and `/static/styles.css` both returned HTTP 200, and the page reported that movie genres were unavailable.

## Demo Part 1 · Postman APIs

Create `TMDB_TOKEN` and `OMDB_API_KEY` in your Postman Local Vault. Use the placeholders below in the request definitions. Show the response body during the demo and keep the Postman Console and resolved credential-bearing URLs off-screen. [Postman Local Vault documentation](https://learning.postman.com/docs/use/postman-vault/postman-vault-secrets/)

| Step | GET request | Show in the response |
| --- | --- | --- |
| 1. Discover movies | `https://api.themoviedb.org/3/discover/movie` with params `language=en-US`, `with_genres=18\|35`, `with_runtime.gte=1`, `with_runtime.lte=90`, `include_adult=false`, `include_video=false`, `sort_by=popularity.desc`, `page=1` | Show `results`, choose a film, and save its `id` as `{{movie_id}}`. |
| 2. Get its IMDb ID | `https://api.themoviedb.org/3/movie/{{movie_id}}/external_ids` | Save `imdb_id` as `{{imdb_id}}`. CineMatch retrieves the same ID by appending `external_ids` when it requests movie details. |
| 3. Compare OMDb JSON and XML | `https://www.omdbapi.com/` with params `apikey={{vault:OMDB_API_KEY}}`, `i={{imdb_id}}`, and `r=json`. Duplicate the request with `r=xml`. | Compare the same title and IMDb rating in the JSON fields and XML attributes. Confirm the IMDb rating is a number for the selected film. |
| 4. Inspect viewing coverage | `https://api.themoviedb.org/3/watch/providers/regions` and `https://api.themoviedb.org/3/movie/{{movie_id}}/watch/providers` | Check for `iso_3166_1=PS` in the regions response. Find a country in the movie's `results` with offers and show its provider groups and TMDB watching link when present. |

For the TMDB requests, use the `Authorization` header with `Bearer {{vault:TMDB_TOKEN}}` and `Accept: application/json`. [TMDB authentication](https://developer.themoviedb.org/docs/authentication-application) · [TMDB discovery](https://developer.themoviedb.org/reference/discover-movie) · [TMDB external IDs](https://developer.themoviedb.org/reference/movie-external-ids) · [TMDB viewing regions](https://developer.themoviedb.org/reference/watch-providers-available-regions)

## Demo Part 2 · Browser

1. Enter **Avery — Drama** and **Sam — Comedy**, one genre each, with a **90-minute** limit. Submit and show the movie titles, runtimes, matched people, group coverage, and ratings. For a live demo, confirm a displayed film's IMDb rating against the OMDb response from Part 1 using that same film's IMDb ID.
2. In **Where to Watch**, choose one supported country, then switch to another. Confirm the same movie titles and order. Choose a country with offers, open **View watching options**, and confirm the TMDB page matches both the movie and country.
3. If there is an extension offer, record the exact participants and genres, starting limit, extra minutes, proposed total, maximum coverage on the current cards, coverage after accepting, and a country with offers. Click **Accept extra time** and confirm the new time, improved coverage, and retained viewing country.

### Verification status

- Live TMDB genres, results, providers, and PS coverage are pending because `TMDB_TOKEN` was unset. The live PS result is unknown. A live OMDb rating and the Postman JSON/XML comparison are pending because `OMDB_API_KEY` was unset. `FLASK_SECRET_KEY` was also unset, so the live browser country switch and extension flow need local configuration.
- Headless Chrome verified the fixture demo with **Avery — Drama**, **Sam — Comedy**, and **90 minutes**. It showed Festival Drama and Evening Comedy, fixture ratings, and a **7-minute** offer. Switching from the **United States** (fixture subscription) to the **United Kingdom** (fixture rental) kept the cards in the same order. The watching link navigated to the expected movie ID and `GB` locale with the response intercepted by the test. Accepting extra time showed The Shared Pick, raised the limit to **97 minutes**, improved best coverage from **1/2 to 2/2**, and kept the United Kingdom selected. The corresponding live demo and external watch page are still pending.
- Milestones 1–4 passed through Flask's test client. Their scripts (`milestone1_verify.py` through `milestone4_verify.py`) and the local browser fixture and verification scripts live under the ignored `.venv/` directory. A fresh checkout contains the Flask app and setup instructions.
