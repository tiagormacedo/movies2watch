<div align="center">

# 🎬 Movies to Watch

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Build](https://img.shields.io/badge/build%20step-none-brightgreen)
[![Demo](https://img.shields.io/badge/Demo-Website-brightgreen)](https://tiagormacedo.github.io/movies2watch/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A curated watchlist of films.

<!-- <img src="screenshot.png" alt="Screenshot of the movies2watch site" width="480"> -->

</div>

Movie data lives in a single YAML file. A Python pipeline enriches each entry with live IMDb, Rotten Tomatoes, and Metacritic ratings from the [OMDb API](https://www.omdbapi.com/), and a vanilla-JS frontend renders it.

🌐 **Live site:** <https://tiagormacedo.github.io/movies2watch/>


## ✨ Features

- Curated watchlist of films.
- IMDb, Rotten Tomatoes, and Metacritic ratings, refreshed weekly by a scheduled GitHub Actions workflow.
- Zero-build static frontend (plain HTML/CSS/JS, no bundler, no framework).


## 🛠️ Technology used

| Layer          | Tools                                                   |
|----------------|---------------------------------------------------------|
| Frontend       | HTML5, CSS3, JavaScript (ES modules) |
| Data pipeline  | Python 3.10+, PyYAML, requests, python-dotenv           |
| Data           | YAML (`movies2watch.yml`)                               |
| Automation     | GitHub Actions (`update-ratings.yml`)                   |


## 🚀 Getting started

### Prerequisites

- **Python 3.10+.**
- **An OMDb API key:** request one for free at [omdbapi.com/apikey.aspx](https://www.omdbapi.com/apikey.aspx).
- **A static file server:** e.g. Python's `http.server`, Node.js `serve`, or PHP's built-in server.

### Local setup

1. Clone this repository and change into its directory:

   ```bash
   git clone https://github.com/tiagormacedo/movies2watch.git
   
   cd movies2watch
   ```

2. Configure environment variables:

   ```env
   EMAIL_ADDRESS=your@email.com
   OMDB_API_KEY=your_omdb_key
   ```

   > [!TIP]
   > `src/.env` is a template that is git-ignored. Never commit your real information 😉

3. Create a virtual environment and activate it (optional, but recommended):

   ```bash
   python -m venv .venv
   
   source .venv/bin/activate       # Linux and macOS, or
   .venv\Scripts\activate.bat      # Windows (cmd), or
   .venv\Scripts\Activate.ps1      # Windows (PowerShell)
   ```

4. Install the Python dependencies and refresh the ratings:

   ```bash
   pip install -r requirements.txt
   
   python src/update_ratings.py movies2watch.yml movies2watch.yml
   ```

   The script reads `movies2watch.yml`, queries OMDb for each entry, and rewrites the file in place with updated ratings. (With no arguments, the Python script writes a `movies2watch-updated.yml` file instead.)

   > [!IMPORTANT]
   > The workflow `.github/workflows/update-ratings.yml` does not use the `.env` file. It reads the necessary keys from the repository secrets.

5. Serve the site and open it in a browser:

   ```bash
   python -m http.server 8000      # using Python, or
   npx serve . -l 8000             # using Node.js (`serve`), or
   php -S localhost:8000           # using PHP's built-in server
   ```

   Then open <http://localhost:8000>.

   Alternatively, you could open the `index.html` directly, but the movie list would not load, because browsers block `fetch()` and ES-module imports on `file://` pages.

   > [!TIP]
   > To view the site with the ratings already committed, skip steps 2--4; that is, clone this repository, change into its directory, serve the website locally, and open it on a browser. The scheduled GitHub workflow re-runs the pipeline (steps 3 and 4) weekly and commits refreshed data to this repo.


## 📂 Project Structure

```text
movies2watch/
├── .github/
│   └── workflows/
│       └── update-ratings.yml    # weekly scheduled OMDb update
├── assets/
│   ├── style.css                 # stylesheets
│   └── script.js                 # fetches YAML and renders the list
├── src/
│   ├── .env                      # committed template (git-ignored)
│   └── update_ratings.py         # OMDb pipeline (read → enrich → write)
├── .gitignore                    # files that must not be tracked by Git
├── index.html                    # main HTML page
├── LICENSE                       # MIT
├── movies2watch.yml              # movie list and ratings served by the site
├── requirements.txt              # requirements to run the Python script
├── screenshot.png                # screenshot displayed above
└── README.md
```


## 🧾 Data Format

Each entry in `movies2watch.yml` has the following shape:

```yaml
- original_title: Megalopolis        # title in the original language
  english_title: Megalopolis         # English title
  directors: F. F. Coppola           # directors of the film
  countries: US                      # countries of the film
  year: 2024                         # year of release
  ref_section: 2025                  # section where the film is listed on the website
  imdb_rating: '4.6'                 # IMDb rating, refreshed weekly by the pipeline
  rt_rating: 46%                     # Rotten Tomatoes rating, refreshed weekly
  mc_rating: 46/100                  # Metacritic rating, refreshed weekly
```

The values shown above are illustrative. The three `*_rating` fields are updated by `src/update_ratings.py` and missing ratings are stored as YAML `null`, which the frontend renders as `-`.


## 📜 License

This project is licensed under the [MIT License](LICENSE).
