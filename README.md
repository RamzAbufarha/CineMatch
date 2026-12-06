# CineMatch – Smart Movie Night Planner

## Group Members
Anas Hamdan Al-Haj - 1230038
Yaqeen Altaweel    - 1231301
 Ramz Abufarha     - 1230963



## Project Description

CineMatch is a web application that helps groups choose a movie based on their genre preferences and available time. It recommends up to three movies, prioritizing group preference coverage and ratings. It also offers optional time extensions and shows streaming availability by country.

## APIs Used

- **TMDB:** Provides movie genres, details, posters, runtimes, and streaming availability.
- **OMDb:** Provides IMDb and other available movie ratings.

## Technologies

Python, Flask, Requests, Jinja2, HTML, and CSS.

## Installation and Running

1. Clone the repository:

```bash
git clone https://github.com/RamzAbufarha/CineMatch.git
```

2. Navigate to the project folder:

```bash
cd CineMatch/assignment1
```

3. Create and activate a virtual environment:

```bash
python -m venv venv
venv\Scripts\activate
```

4. Install dependencies:

```bash
pip install -r requirements.txt
```

5. Create a `.env` file based on `.env.example` and add your TMDB token, OMDb API key, and Flask secret key.

6. Run the application:

```bash
python app.py
```

7. Open `http://127.0.0.1:5000/` in your browser.

