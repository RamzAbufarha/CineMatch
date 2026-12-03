# CineMatch · Assignment 1

CineMatch recommends up to three movies for a group of one to five people. Each person chooses one or two genres, and the group sets a time limit of 45–240 minutes. Results prioritize group coverage and use ratings to break ties. If more time could improve coverage, the group can accept an offer of up to 15 additional minutes. Where to Watch shows offers for the country selected by the group.

## Team

| Name | Student ID |
| --- | --- |
| Anas Hamdan Al Haj | 1230038 |
| Ramz Abufarha | 1230963 |
| Yaqeen Al Taweel | 1231301 |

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

Import [CineMatch.postman_collection.json](CineMatch.postman_collection.json). Use local values for the collection variables `tmdb_token` and `omdb_api_key`. Keep their shared and exported values blank. If you use Postman Local Vault, replace the credential references in your local requests with `{{vault:TMDB_TOKEN}}` and `{{vault:OMDB_API_KEY}}`, respectively. The TMDB requests use Bearer authorization, and the OMDb requests use the `apikey` query parameter. Show the response body during the demo and keep the Postman Console and resolved credential-bearing URLs off-screen. [Postman Local Vault documentation](https://learning.postman.com/docs/use/postman-vault/postman-vault-secrets/)

| Step | Collection requests | Show in the response |
| --- | --- | --- |
| 1. Discover movies | **TMDB - Genre List**, then **TMDB - Discover OR**. The collection uses Comedy or Action (`35\|28`) and a 90-minute limit. | Choose a result and manually copy its `id` into the collection variable `tmdb_movie_id`. |
| 2. Get its IMDb ID | **TMDB - Movie Details** sends `/3/movie/{{tmdb_movie_id}}` with `append_to_response=external_ids`. | Manually copy `external_ids.imdb_id` into the collection variable `imdb_id`. |
| 3. Compare OMDb JSON and XML | **OMDb - Movie Ratings JSON** and **OMDb - Movie Ratings XML** both send `i={{imdb_id}}`, with `r=json` and `r=xml` respectively. Use `tt0096283` to repeat the verified example. | Both formats returned **My Neighbor Totoro** and an IMDb rating of **8.1/10**, matching CineMatch. Compare the JSON fields with the XML attributes. |
| 4. Inspect viewing coverage | **TMDB - Watch Regions** and **TMDB - Movie Watch Providers**. The latter sends `/3/movie/{{tmdb_movie_id}}/watch/providers`. | On December 3, 2026, Watch Regions listed **Palestinian Territories** (`iso_3166_1=PS`). Check the movie's `results` for the selected country to see its offer groups and watching link when available. Offers depend on both title and country. |

The collection also includes an AND discovery comparison, a repeat search with a 105-minute cap, and an OMDb invalid-ID example. [TMDB authentication](https://developer.themoviedb.org/docs/authentication-application) · [TMDB discovery](https://developer.themoviedb.org/reference/discover-movie) · [TMDB viewing regions](https://developer.themoviedb.org/reference/watch-providers-available-regions)

## Demo Part 2 · Browser

1. Enter **Anas — Animation**, **Ramz — Fantasy**, and **Yaqeen — Horror**, one genre each, and submit with an **85-minute** limit. Show the movie titles, runtimes, ratings, and group coverage. The best match covered **2 of 3** participants in the live demo.
2. Click **Accept extra time** on the **9-minute** offer. In the live run, **La venganza del Charro Negro** appeared first at the new **94-minute** limit and covered **3 of 3** participants.
3. In **Where to Watch**, compare **United States** and **United Kingdom** on the same results. The live switch changed the offers and preserved the movie titles and order. Open **View watching options** on a card with a link to show its external watching page.

### Verification status

- The live checks covered the OMDb JSON/XML rating match, TMDB region coverage, the browser country switch, and time-extension acceptance described above. The project owner manually checked the external **View watching options** link.
- The separate headless Chrome fixture demo used **Avery — Drama**, **Sam — Comedy**, and **90 minutes**. It verified fixture ratings, a US-to-UK switch with stable card order, and acceptance of a **7-minute** offer that improved best coverage from **1/2 to 2/2**. The fixture test intercepted the watching-link destination.
- Milestones 1–4 passed through Flask's test client. Their scripts (`milestone1_verify.py` through `milestone4_verify.py`) and the local browser fixture and verification scripts live under the ignored `.venv/` directory. A fresh checkout contains the Flask app and setup instructions.

### OMDb tests in a fresh checkout

After installing `requirements.txt`, run the team's mocked OMDb tests in PowerShell from the repository root. The tests use Python's standard-library `unittest` and the existing `requests` dependency. They need no API credentials or extra test packages.

```powershell
Set-Location assignment1
..\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_omdb.py' -v
```
