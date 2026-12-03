# Autocomplete Engine

A fast prefix autocomplete web app built with Python and Flask. It uses a **Top-K Cached Trie** to return popularity-ranked suggestions from **333,333+ English words** in $O(P)$ time and compares work saved against a linear scan on every keystroke.

## Features

- **Live Prefix Search:** Instant Top 5, Top 10, or All suggestions ranked by popularity.
- **Work-Saved Report:** Compares Linear Scan vs. Cached Trie (operations, time, % work avoided, and agreement check) with a live Trie path visualizer.
- **Scaling Benchmark:** Tests average search speed across 1K, 10K, 50K, and 100K words.
- **Live Word Management:** Add, update, delete, or click-to-boost words without reloading, plus custom CSV/TXT file upload.

## Tech Stack

Python, Flask, HTML5, CSS3, JavaScript.

## How to Run

```bash
git clone [https://github.com/Shaik-Sohel8/Autocomplete-Engine.git](https://github.com/Shaik-Sohel8/Autocomplete-Engine.git)
cd Autocomplete-Engine
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install flask
python download_data.py       # Downloads words.txt (333,333 words)
python app.py
```

Open `http://127.0.0.1:5001` in your browser.

## Project Files

- `engine.py` — Linear Search, Top-K Cached Trie, and benchmark logic
- `app.py` — Flask server and API routes
- `download_data.py` — Downloads the word-frequency dataset
- `templates/index.html`, `static/style.css`, `static/script.js` — Frontend UI