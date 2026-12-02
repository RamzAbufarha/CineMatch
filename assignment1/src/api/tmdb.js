

const BASE_URL = "https://api.themoviedb.org/3";
const IMAGE_URL = "https://image.tmdb.org/t/p/w500";

const TOKEN = import.meta.env.VITE_TMDB_TOKEN;

async function tmdbRequest(endpoint, params = {}, signal) {
    if (!TOKEN) {
        throw new Error("TMDB access token is missing.");
    }

    const url = new URL(BASE_URL + endpoint);

    Object.entries(params).forEach(([key, value]) => {
        url.searchParams.set(key, value);
    });

    const response = await fetch(url, {
        method: "GET",
        headers: {
            Authorization: `Bearer ${TOKEN}`,
            Accept: "application/json"
        },
        signal
    });

    if (!response.ok) {
        if (response.status === 401) {
            throw new Error("Invalid TMDB access token.");
        }

        if (response.status === 429) {
            throw new Error("Too many TMDB requests. Try again later.");
        }

        throw new Error(`TMDB request failed: ${response.status}`);
    }

    return await response.json();
}

export async function getGenres(signal) {
    const data = await tmdbRequest(
        "/genre/movie/list",
        { language: "en-US" },
        signal
    );

    return data.genres;
}

export async function discoverMovies(
    genreIds,
    minMinutes,
    maxMinutes,
    page = 1,
    signal
) {
    const data = await tmdbRequest(
        "/discover/movie",
        {
            language: "en-US",
            include_adult: false,
            include_video: false,
            sort_by: "popularity.desc",
            with_genres: genreIds.join("|"),
            "with_runtime.gte": minMinutes,
            "with_runtime.lte": maxMinutes,
            page: page
        },
        signal
    );

    return {
        movies: data.results,
        totalPages: data.total_pages
    };
}

export async function getMovieDetails(movieId, signal) {
    const data = await tmdbRequest(
        `/movie/${movieId}`,
        {
            language: "en-US",
            append_to_response: "external_ids"
        },
        signal
    );

    return {
        id: data.id,
        imdbId: data.external_ids?.imdb_id || data.imdb_id || null,
        title: data.title,
        runtime: data.runtime,
        overview: data.overview,
        genres: data.genres || [],
        genreIds: (data.genres || []).map(genre => genre.id),
        posterUrl: getPosterUrl(data.poster_path),
        tmdbRating: data.vote_average,
        releaseDate: data.release_date
    };
}

export function getPosterUrl(posterPath) {
    if (!posterPath) {
        return null;
    }

    return IMAGE_URL + posterPath;
}
