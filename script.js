// `ref_section` value standing in for movies with missing/blank data.
const DEFAULT_SECTION = null;

// Import the yaml parser dynamically and cache it.
let yamlParserPromise = null;
function getYAMLParser() {
    yamlParserPromise ??= import("https://esm.sh/yaml@2.9.1")
        .then((yaml) => yaml.parse)
        .catch((err) => {
            yamlParserPromise = null;
            throw err;
        });
    return yamlParserPromise;
}

// Fetch the movies YAML file and parse it into a JS value.
async function loadMovies() {
    const parseYAML = await getYAMLParser();
    const response = await fetch("movies2watch.yml");
    if (!response.ok) {
        throw new Error(`Could not load movies2watch.yml (HTTP ${response.status})`);
    }
    return parseYAML(await response.text());
}

// Accept either: a top-level list of movies, or a top-level `movies` key.
function extractMovieList(doc) {
    if (Array.isArray(doc)) return doc;
    if (doc !== null && typeof doc === "object" && Array.isArray(doc.movies)) {
        return doc.movies;
    }
    throw new TypeError(
        'movies2watch.yml must contain a list of movies (a top-level list, or a top-level "movies" key).',
    );
}

// Normalize a `ref_section` value.
function normalizeSection(raw) {
    if (typeof raw === "number" && Number.isFinite(raw)) return raw;
    if (typeof raw === "string" && raw.trim() !== "") {
        const trimmed = raw.trim();
        const asNumber = Number(trimmed);
        return Number.isNaN(asNumber) ? trimmed : asNumber;
    }
    return DEFAULT_SECTION;
}

// Map<section, movie[]> with each section mapped to its movies in
// first-appearance order.
function groupMoviesBySection(movies) {
    const sections = new Map();
    for (const movie of movies) {
        if (typeof movie !== "object" || movie === null || Array.isArray(movie)) continue;
        const section = normalizeSection(movie.ref_section);
        let bucket = sections.get(section);
        if (bucket === undefined) {
            bucket = [];
            sections.set(section, bucket);
        }
        bucket.push(movie);
    }
    return new Map(
        [...sections.entries()].sort(([a], [b]) => {
            if (a === DEFAULT_SECTION) return b === DEFAULT_SECTION ? 0 : -1;
            if (b === DEFAULT_SECTION) return 1;
            const diff = Number(b) - Number(a);
            return Number.isNaN(diff) ? 0 : diff;
        }),
    );
}

// Construct a rating badge: a `span` with a class and text content.
function createBadge(className, label) {
    const badge = document.createElement("span");
    badge.className = className;
    badge.textContent = label;
    return badge;
}

// Normalize a field for display: missing/`null` → " - ", arrays →
// comma-separated list (or " - " when empty), anything else → its string form.
function formatField(value) {
    if (value == null) return " - ";
    if (Array.isArray(value)) {
        const items = value.filter((item) => item != null && String(item).trim() !== "");
        return items.length > 0 ? items.map(String).join(", ") : " - ";
    }
    return String(value);
}

// Build the `li` for a single movie.
function createMovieItem(movie) {
    const {
        english_title: title,
        directors,
        countries,
        year,
        imdb_rating: imdbRating,
        rt_rating: rtRating,
        mc_rating: mcRating,
    } = movie;

    const imdbBadge = createBadge("badge badge-imdb", `IMDb: ${formatField(imdbRating)}`);
    const rtBadge = createBadge("badge badge-rt", `RT: ${formatField(rtRating)}`);
    const mcBadge = createBadge("badge badge-mc", `Metascore: ${formatField(mcRating).replace(/\/100$/, "")}`);

    const li = document.createElement("li");
    li.append(
        `${formatField(title)} - ${formatField(directors)} (${formatField(countries)}, ${formatField(year)}) `,
        imdbBadge, " ", rtBadge, " ", mcBadge,
    );
    return li;
}

// Build the shell of one section: an `li` carrying a heading (except for the
// unsectioned `null` group, which gets no header at all) and the empty
// sublist that will receive its movies.
function createSectionShell(name) {
    const item = document.createElement("li");
    item.className = "movie-section";

    if (name !== DEFAULT_SECTION) {
        const heading = document.createElement("h2");
        heading.className = "movie-section-title";
        heading.textContent = name;
        item.append(heading);
    }

    const sublist = document.createElement("ul");
    sublist.className = "movie-section-list";
    item.append(sublist);

    return { item, sublist };
}

// Render a status/error line inside the list, so failures are visible to the
// user.
function showListMessage(list, message, className = "movie-list-message") {
    list.removeAttribute("aria-busy");
    const li = document.createElement("li");
    li.className = className;
    li.textContent = message;
    list.replaceChildren(li);
}

// Update the HTML by adding the movies to the `ul` with `id=movie-list`.
async function displayMovies() {
    // Get the empty `ul` with `id=movie-list`.
    const list = document.getElementById("movie-list");
    if (!list) {
        console.error('Element with id="movie-list" not found.');
        return;
    }

    try {
        // Fetch, parse, and validate. Every failure mode (no parser, no file,
        // bad YAML, wrong structure) lands in the catch below and overwrites
        // the initial "Loading…" placeholder with an error message.
        const movieList = extractMovieList(await loadMovies());

        // Build everything offline: each movie `li` is appended to its
        // section's still-detached `sublist`, so nothing touches the live DOM
        // until the single `replaceChildren` at the very end.
        const fragment = document.createDocumentFragment();
        let renderedSections = 0;
        for (const [section, moviesInSection] of groupMoviesBySection(movieList)) {
            const { item, sublist } = createSectionShell(section);
            for (const movie of moviesInSection) sublist.append(createMovieItem(movie));
            fragment.append(item);
            renderedSections++;
        }

        // Nothing to render (empty list, all entries skipped, or only excluded
        // sections): say so instead of leaving a blank page.
        if (renderedSections === 0) {
            showListMessage(
                list,
                movieList.length === 0 ? "No movies found in movies2watch.yml." : "No movies to display.",
            );
            return;
        }

        // Append the prepared fragment to the `ul` list. `replaceChildren()`
        // also clears anything the list might already contain.
        list.removeAttribute("aria-busy");
        list.replaceChildren(fragment);
    } catch (err) {
        console.error("Failed to load, parse, or render movies:", err);
        showListMessage(list, "Could not load the movie list — see the console for details.");
    }
}

// Run after the DOM is ready.
displayMovies().catch(console.error);
