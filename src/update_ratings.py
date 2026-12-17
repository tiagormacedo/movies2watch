"""
Update the ratings in a YAML movie list by querying OMDb.

Usage:
    python update_ratings.py [infile] [outfile]

Reads OMDB_API_KEY (and optionally EMAIL_ADDRESS, used for the User-Agent)
from the environment / a .env file. Writes an updated YAML file; exit codes:
0 success, 1 failure, 2 missing configuration.
"""

import argparse
import os
import requests
import sys
import tempfile
import yaml

from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from typing import Any
from urllib3.util.retry import Retry


# OMDb base URL used in the requests.
BASE_URL = "https://www.omdbapi.com/"

# OMDb errors that would fail for every title.
FATAL_OMDB_ERRORS = ("Invalid API key!", "Request limit reached!", "Daily limit reached!")

class OmdbError(RuntimeError):
    """OMDb reported an error (not found, invalid key, ...)."""


def redact(text: str, secret: str) -> str:
    """Return `text` with `secret` scrubbed, so the API key never reaches logs."""
    return text.replace(secret, "[redacted]") if secret else text


def build_session(email_address: str) -> requests.Session:
    """Build a requests session with retry and backoff for transient failures
    (429/5xx) and a polite, contactable User-Agent."""
    retry = Retry(
        total=4,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=frozenset({"GET"}),
    )
    session = requests.Session()
    for scheme in ("https://", "http://"):
        session.mount(scheme, HTTPAdapter(max_retries=retry))
    session.headers.update({
        "User-Agent": f"Movies to Watch 0.0.1 (contact: {email_address})",
        "Accept": "application/json",
    })
    return session


def query_omdb(session: requests.Session, api_key: str, title: str) -> dict[str, Any]:
    """Query OMDb for the metadata of one movie (by title)."""
    params = {"apikey": api_key, "t": title, "type": "movie"}
    response = session.get(BASE_URL, params=params, timeout=(5, 30))
    response.raise_for_status()
    try:
        data = response.json()
    except ValueError as exc:
        raise OmdbError("invalid JSON payload") from exc
    if not isinstance(data, dict):
        raise OmdbError(f"unexpected payload {type(data).__name__}")
    if data.get("Response") != "True":
        raise OmdbError(str(data.get("Error", "unknown error")))
    return data


def load_movies(infile: str) -> list[dict]:
    """Read and validate the YAML movies list. Accepts either a top-level
    sequence of movie mappings or a top-level mapping with a `movies` key."""
    with open(infile, encoding="utf-8") as f:
        doc = yaml.safe_load(f)
    if isinstance(doc, list):
        movies = doc
    elif isinstance(doc, dict) and isinstance(doc.get("movies"), list):
        movies = doc["movies"]
    else:
        raise ValueError("expected a YAML sequence of movie mappings")
    if not all(isinstance(m, dict) for m in movies):
        raise ValueError("every movie entry must be a mapping")
    return movies


def dump_movies(movies: list[dict], outfile: str) -> None:
    """Write YAML atomically: dump to a temp file next to the target, then
    os.replace() it, so an interrupted run cannot leave a truncated file."""
    tmp_path = None
    try:
        directory = os.path.dirname(os.path.abspath(outfile))
        fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".yml.tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            yaml.safe_dump(movies, f, allow_unicode=True, sort_keys=False)
        os.replace(tmp_path, outfile)
        tmp_path = None
    finally:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def update_ratings(infile: str, outfile: str, api_key: str, email_address: str) -> bool:
    """Enrich a YAML watchlist with OMDb ratings and write it to `outfile`.
    Per-title failures are skipped and reported. The run fails outright if
    nothing could be updated. Returns True on success and False on fails."""
    try:
        movies = load_movies(infile)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(f"Could not read {infile}: {exc}", file=sys.stderr)
        return False

    if not movies:
        print(f"Warning: {infile} contains no movie entries", file=sys.stderr)

    fetched = 0
    cache: dict[str, dict[str, Any] | None] = {}
    with build_session(email_address) as session:
        for item in movies:
            title = item.get("english_title")
            if not isinstance(title, str) or not title.strip():
                print(f"Skipping entry with missing/invalid title: {item}", file=sys.stderr)
                continue
            title = title.strip()
            if title in cache:
                data = cache[title]
            else:
                try:
                    data = query_omdb(session, api_key, title)
                except requests.RequestException as exc:
                    print(f"Failed to fetch {title!r}: {redact(str(exc), api_key)}", file=sys.stderr)
                    data = None
                except OmdbError as exc:
                    print(f"Failed to fetch {title!r}: {exc}", file=sys.stderr)
                    if any(marker in str(exc) for marker in FATAL_OMDB_ERRORS):
                        print("Aborting: this OMDb error would fail every remaining title.",
                              file=sys.stderr)
                        return False
                    data = None
                cache[title] = data
            if data is None:
                continue

            ratings = {r.get("Source"): r.get("Value") for r in data.get("Ratings") or []}
            imdb = data.get("imdbRating")
            item["imdb_rating"] = None if imdb in (None, "N/A") else imdb
            item["rt_rating"] = ratings.get("Rotten Tomatoes")
            item["mc_rating"] = ratings.get("Metacritic")
            fetched += 1

    if movies and fetched == 0:
        print("No entries could be updated; leaving the output file untouched.", file=sys.stderr)
        return False

    try:
        dump_movies(movies, outfile)
    except (OSError, yaml.YAMLError) as exc:
        print(f"Could not write {outfile}: {exc}", file=sys.stderr)
        return False

    print(f"Updated {fetched}/{len(movies)} entries -> {outfile}")
    return True


def main(argv: list[str] | None = None) -> int:
    """Main function. It reads the CLI arguments, loads the secret
    information, and updates the movies data file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("infile", nargs="?", default="../movies2watch.yml")
    parser.add_argument("outfile", nargs="?", default="../movies2watch-updated.yml")
    args = parser.parse_args(argv)

    load_dotenv()
    api_key = os.getenv("OMDB_API_KEY", "").strip()
    email_address = os.getenv("EMAIL_ADDRESS", "")

    if not api_key:
        print("OMDB_API_KEY environment variable is not set", file=sys.stderr)
        return 2

    return 0 if update_ratings(args.infile, args.outfile, api_key, email_address) else 1


if __name__ == "__main__":
    sys.exit(main())
