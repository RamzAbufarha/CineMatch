
import unittest
import requests

from unittest.mock import patch, Mock

from api.omdb import (
    normalize_rating,
    normalize_ratings,
    get_ratings,
    clear_ratings_cache
)


class TestOMDb(unittest.TestCase):

    def setUp(self):
        clear_ratings_cache()

    def test_valid_rating(self):
        self.assertEqual(normalize_rating("8.5"), 8.5)

    def test_zero_rating(self):
        self.assertEqual(normalize_rating("0"), 0)

    def test_missing_rating(self):
        self.assertIsNone(normalize_rating(None))

    def test_unavailable_rating(self):
        self.assertIsNone(normalize_rating("N/A"))

    def test_invalid_rating(self):
        for value in ["abc", "", "-1", "11", "NaN", "Infinity"]:
            with self.subTest(value=value):
                self.assertIsNone(normalize_rating(value))

    def test_normalize_ratings(self):
        data = {
            "imdbRating": "8.7",
            "Ratings": [
                {
                    "Source": "Internet Movie Database",
                    "Value": "8.7/10"
                },
                {
                    "Source": "Rotten Tomatoes",
                    "Value": "90%"
                },
                {
                    "Source": "Metacritic",
                    "Value": "N/A"
                }
            ]
        }

        result = normalize_ratings(data)

        self.assertEqual(result["imdbRating"], 8.7)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["extraRatings"]), 1)
        self.assertEqual(
            result["extraRatings"][0]["source"],
            "Rotten Tomatoes"
        )

    def test_all_ratings_unavailable(self):
        result = normalize_ratings({
            "imdbRating": "N/A",
            "Ratings": []
        })

        self.assertIsNone(result["imdbRating"])
        self.assertEqual(result["extraRatings"], [])
        self.assertEqual(result["status"], "unavailable")

    def test_missing_imdb_id(self):
        result = get_ratings(None)

        self.assertIsNone(result["imdbRating"])
        self.assertEqual(result["status"], "missing_id")

    @patch("api.omdb.os.getenv", return_value=None)
    def test_missing_api_key(self, mock_env):
        result = get_ratings("tt0816692")

        self.assertEqual(result["status"], "missing_key")

    @patch("api.omdb.os.getenv", return_value="test_key")
    @patch("api.omdb.requests.get")
    def test_successful_request(self, mock_get, mock_env):
        response = Mock()
        response.ok = True

        response.json.return_value = {
            "Response": "True",
            "imdbRating": "8.7",
            "Ratings": []
        }

        mock_get.return_value = response

        result = get_ratings("tt0816692")

        self.assertEqual(result["imdbRating"], 8.7)
        self.assertEqual(result["status"], "ok")

    @patch("api.omdb.os.getenv", return_value="test_key")
    @patch("api.omdb.requests.get")
    def test_api_error(self, mock_get, mock_env):
        response = Mock()
        response.ok = True

        response.json.return_value = {
            "Response": "False",
            "Error": "Movie not found!"
        }

        mock_get.return_value = response

        result = get_ratings("invalid_id")

        self.assertIsNone(result["imdbRating"])
        self.assertEqual(result["status"], "api_error")

    @patch("api.omdb.os.getenv", return_value="test_key")
    @patch("api.omdb.requests.get")
    def test_http_error(self, mock_get, mock_env):
        response = Mock()
        response.ok = False
        response.status_code = 401

        mock_get.return_value = response

        result = get_ratings("tt0816692")

        self.assertEqual(result["status"], "http_error_401")

    @patch("api.omdb.os.getenv", return_value="test_key")
    @patch("api.omdb.requests.get")
    def test_network_error(self, mock_get, mock_env):
        mock_get.side_effect = requests.exceptions.ConnectionError()

        result = get_ratings("tt0816692")

        self.assertEqual(result["status"], "network_error")
        self.assertIsNone(result["imdbRating"])

    @patch("api.omdb.os.getenv", return_value="test_key")
    @patch("api.omdb.requests.get")
    def test_timeout(self, mock_get, mock_env):
        mock_get.side_effect = requests.exceptions.Timeout()

        result = get_ratings("tt0816692")

        self.assertEqual(result["status"], "timeout")

    @patch("api.omdb.os.getenv", return_value="test_key")
    @patch("api.omdb.requests.get")
    def test_cache(self, mock_get, mock_env):
        response = Mock()
        response.ok = True

        response.json.return_value = {
            "Response": "True",
            "imdbRating": "8.7",
            "Ratings": []
        }

        mock_get.return_value = response

        first_result = get_ratings("tt0816692")
        second_result = get_ratings("tt0816692")

        self.assertEqual(first_result, second_result)
        self.assertEqual(mock_get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
