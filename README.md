# Autocomplete Engine

A fast, popularity-ranked prefix autocomplete engine built from scratch in pure Python and Flask. It demonstrates how a **Top-K Cached Trie (Prefix Tree)** keeps search instant as the dictionary scales to **333,333+ real English words**, while proving the exact work saved against a linear scan on every keystroke.

---

## Features

- **Real-World Word Corpus Loader**: Parses `.txt` or `.csv` files (`word,popularity`), trims whitespace, normalizes to lowercase, merges duplicates, skips malformed rows, and reports total words, Trie nodes created, and build time.
- **Live Prefix Autocomplete**: Instant keystroke suggestions ranked by popularity (with alphabetical tie-breaking), bold prefix highlighting, keyboard navigation (`↑`, `↓`, `Enter`), and selectable **Top 5**, **Top 10**, or **All** results.
- **Work-Saved Report & Verification**: Runs every query through both a **Linear Scan** and the **Cached Trie**, displaying operations checked, execution time (`ms` / `µs`), percentage of work avoided, and a live **`✓ Both methods agree`** correctness check.
- **Trie Path Visualizer**: Displays each letter node traversed along the Trie along with the exact count of remaining valid words under that prefix.
- **1-Click Scaling Benchmark**: Benchmarks average Top-5 search latency across **1,000**, **10,000**, **50,000**, and **100,000** words to prove that Trie lookup time stays constant as the word list grows.
- **Live Dictionary Management**:
  - **Click-to-Boost**: Click any suggestion to increase its popularity (+20%) and watch rankings update immediately.
  - **Add / Update / Delete**: Modify words live without reloading the dictionary—empty Trie branches are pruned and ancestor Top-K caches are repaired bottom-up.
  - **Custom CSV / TXT Upload**: Upload any custom `word,popularity` file and reset back to the default 333K dataset anytime.

---

## How It Works (Data Structure & Complexity)

Instead of scanning every word in a list on each keystroke, words are organized into a **Trie** where shared prefixes share the same path. Each node tracks:
- `children`: dictionary mapping each next character to its child `TrieNode`
- `subtree_count`: total number of valid words underneath that node
- `top_k`: pre-sorted cache of the top 10 most popular words under that prefix

| Operation | Linear Scan (Baseline) | Top-K Cached Trie |
| :--- | :--- | :--- |
| **Top-K Prefix Search** | $O(N \cdot P + M \log M)$ | **$O(P)$** |
| **All Matches Search** | $O(N \cdot P + M \log M)$ | $O(P + S + M \log M)$ |
| **Live Add / Update / Delete** | $O(N)$ | **$O(L \cdot \Sigma \cdot K)$** *(updates only nodes along the word's path)* |

*Where $N$ = total words, $P$ = prefix length, $L$ = word length, $M$ = matching words, $S$ = nodes in the matching subtree, $K$ = top results cached (`10`), and $\Sigma$ = branching factor ($\le 26$).*

**Space–Time Tradeoff**: Caching the top-10 suggestions at every Trie node uses extra RAM and adds a one-time startup build cost (~1.8 s for 333K words) in exchange for constant-time $O(P)$ lookups on millions of read queries.

---

## Project Structure

```text
smart-autocomplete/
├── download_data.py     # Downloads 333,333-word frequency dataset (words.txt)
├── engine.py            # Pure Python LinearSearchEngine, CachedTrieEngine & benchmark logic
├── app.py               # Flask web server & REST API endpoints
├── templates/
│   └── index.html       # Clean single-page UI
├── static/
│   ├── style.css        # Responsive CSS styling (zero external dependencies)
│   └── script.js        # Debounced live fetch, Trie visualizer & benchmark UI
└── .gitignore
```

---

## Tech Stack

- **Core Algorithms & Data Structures**: Pure Python (no external DSA or search libraries)
- **Backend API**: Flask
- **Frontend**: Vanilla HTML5, CSS3, JavaScript (`fetch`, `async/await`)
- **Dataset**: Google Web Trillion Word Corpus (`count_1w.txt` — 333,333 English words with popularity counts)

---

## Getting Started

### 1. Clone the repository
```bash
git clone [https://github.com/Shaik-Sohel8/Autocomplete-Engine.git](https://github.com/Shaik-Sohel8/Autocomplete-Engine.git)
cd Autocomplete-Engine
```

### 2. Create a virtual environment and install Flask
```bash
python3 -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
pip install flask
```

### 3. Download the dataset (if `words.txt` is not present)
```bash
python download_data.py
```

### 4. Run the application
```bash
python app.py
```

Open your browser and visit:
```text
[http://127.0.0.1:5001](http://127.0.0.1:5001)
```

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/info` | Returns total words, Trie node count, and build time |
| `GET` | `/api/search?q=<prefix>&k=<5\|10\|all>` | Runs Linear & Trie search, returns ranked results and work-saved metrics |
| `POST` | `/api/word` | Adds a new word or updates an existing word's popularity |
| `POST` | `/api/delete` | Deletes a word live and prunes unused Trie nodes |
| `POST` | `/api/boost` | Increases a clicked suggestion's popularity score |
| `POST` | `/api/benchmark` | Runs scaling benchmark across 1K, 10K, 50K, and 100K words |
| `POST` | `/api/upload` | Loads a custom `.csv` or `.txt` (`word,popularity`) file |
| `POST` | `/api/reset` | Restores the default 333,333-word dictionary |

---

## Edge Cases Handled

- Empty or whitespace-only queries (returns cleanly without scanning)
- Uppercase letters & extra spaces (normalized automatically)
- Non-alphabetic characters / symbols (clean HTTP `400` validation message)
- Queries longer than 64 characters (rejected safely)
- Prefixes with zero matches (stops immediately at the first missing letter node)
- Exact-word prefixes (e.g., `"pro"` or `"a"` included when present in the dictionary)
- Malformed rows, headers, negative frequencies, and duplicate entries in uploaded CSV/TXT files

---

## Future Improvements

- **Compressed Trie (Radix Tree)**: Merge single-child chains to significantly reduce memory usage.
- **Typo Tolerance**: Suggest close matches (e.g., `"aple"` → `"apple"`) using Levenshtein edit distance.
- **Recent Search History**: Persist user selections in `localStorage` and surface recent queries first.