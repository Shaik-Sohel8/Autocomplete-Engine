import random
import string
import time


def parse_word_lines(lines, limit=None):
    """
    Cleans lines from a TXT or CSV file ('word,popularity' or 'word popularity').
    Lowercases words, skips headers/invalid rows, and merges duplicates.
    """
    word_map = {}
    skipped = 0

    for line in lines:
        raw = line.strip()
        if not raw:
            continue

        parts = raw.replace(",", " ").replace("\t", " ").split()
        if len(parts) < 2:
            skipped += 1
            continue

        word = parts[0].lower()
        try:
            freq = int(float(parts[1]))
        except ValueError:
            skipped += 1  # Skips header rows like "word,popularity"
            continue

        if not word.isalpha() or freq <= 0:
            skipped += 1
            continue

        word_map[word] = word_map.get(word, 0) + freq

    # Most popular first, alphabetical tie-breaker
    words = sorted(word_map.items(), key=lambda item: (-item[1], item[0]))
    if limit is not None:
        words = words[:limit]

    return words, skipped


def load_words_from_file(filepath="words.txt", limit=None):
    try:
        with open(filepath, "r", encoding="utf-8") as file:
            return parse_word_lines(file, limit=limit)
    except FileNotFoundError:
        raise FileNotFoundError(
            f"Dataset '{filepath}' not found. Run download_data.py first."
        )


# ============================================================
# ENGINE 1: LINEAR SCAN (BASELINE — CHECKS EVERY WORD)
# ============================================================
class LinearSearchEngine:
    def __init__(self, words):
        self.words = list(words)  # [(word, freq), ...]

    def search(self, prefix, k=5):
        start = time.perf_counter_ns()
        ops = 0
        matches = []

        for word, freq in self.words:
            ops += 1
            if word.startswith(prefix):
                matches.append((word, freq))

        matches.sort(key=lambda item: (-item[1], item[0]))
        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000

        results = matches if k is None else matches[:k]
        return {
            "suggestions": results,
            "ops": ops,
            "matched_count": len(matches),
            "time_ms": round(elapsed_ms, 5),
        }

    def add_or_update(self, word, new_freq):
        for i, (w, _) in enumerate(self.words):
            if w == word:
                self.words[i] = (word, new_freq)
                return
        self.words.append((word, new_freq))

    def delete(self, word):
        for i, (w, _) in enumerate(self.words):
            if w == word:
                self.words.pop(i)
                return True
        return False


# ============================================================
# ENGINE 2: TOP-K CACHED TRIE (WITH SUBTREE COUNTS & LIVE DELETE)
# ============================================================
class TrieNode:
    def __init__(self):
        self.children = {}      # {'a': TrieNode(), ...}
        self.is_word = False    # True if a complete word ends here
        self.word = None        # The full word if is_word is True
        self.freq = 0           # Popularity if is_word is True
        self.subtree_count = 0  # How many valid words exist under this prefix
        self.top_k = []         # Cached top-K most popular (word, freq) pairs


class CachedTrieEngine:
    def __init__(self, words, max_k=10):
        self.root = TrieNode()
        self.max_k = max_k
        self.node_count = 0     # Counts letter nodes created in the Trie

        # Words arrive pre-sorted (highest popularity first), so initial build is extra fast
        for word, freq in words:
            self._fast_insert(word, freq)

    def _fast_insert(self, word, freq):
        """Fast startup insertion for pre-sorted unique words."""
        node = self.root
        node.subtree_count += 1
        for ch in word:
            if ch not in node.children:
                node.children[ch] = TrieNode()
                self.node_count += 1
            node = node.children[ch]
            node.subtree_count += 1
            if len(node.top_k) < self.max_k:
                node.top_k.append((word, freq))

        node.is_word = True
        node.word = word
        node.freq = freq

    def _recompute_top_k(self, node):
        """
        Rebuilds a single node's Top-K cache from its own word + its children's Top-K.
        Because a node's Top-K can only come from itself or its children's Top-K,
        this stays 100% accurate after ANY add, update (higher or lower), or delete!
        """
        candidates = []
        if node.is_word:
            candidates.append((node.word, node.freq))
        for child in node.children.values():
            candidates.extend(child.top_k)
        candidates.sort(key=lambda item: (-item[1], item[0]))
        node.top_k = candidates[: self.max_k]

    def add_or_update(self, word, freq, is_new):
        """Inserts a new word or updates an existing word's popularity live."""
        node = self.root
        path = [node]
        if is_new:
            node.subtree_count += 1

        for ch in word:
            if ch not in node.children:
                node.children[ch] = TrieNode()
                self.node_count += 1
            node = node.children[ch]
            if is_new:
                node.subtree_count += 1
            path.append(node)

        node.is_word = True
        node.word = word
        node.freq = freq

        # Refresh Top-K caches bottom-up along only the touched path
        for n in reversed(path):
            self._recompute_top_k(n)

    def delete(self, word):
        """Deletes a word live, prunes empty branches, and refreshes Top-K caches."""
        node = self.root
        path = [node]
        for ch in word:
            if ch not in node.children:
                return False
            node = node.children[ch]
            path.append(node)

        if not node.is_word:
            return False

        node.is_word = False
        node.word = None
        node.freq = 0

        # Walk backwards from leaf to root, updating counts, pruning empty nodes, refreshing cache
        for i in range(len(word), 0, -1):
            curr = path[i]
            parent = path[i - 1]
            ch = word[i - 1]

            curr.subtree_count -= 1
            if curr.subtree_count == 0 and not curr.children:
                del parent.children[ch]
                self.node_count -= 1
            else:
                self._recompute_top_k(curr)

        self.root.subtree_count -= 1
        self._recompute_top_k(self.root)
        return True

    def _collect_all(self, node, out):
        """Simple DFS traversal used only when the user asks for 'All' matches."""
        visited = 1
        if node.is_word:
            out.append((node.word, node.freq))
        for child in node.children.values():
            visited += self._collect_all(child, out)
        return visited

    def search(self, prefix, k=5):
        start = time.perf_counter_ns()
        node = self.root
        path_trace = []
        nodes_visited = 0

        for ch in prefix:
            nodes_visited += 1
            if ch not in node.children:
                path_trace.append({"char": ch, "count": 0, "found": False})
                elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
                return {
                    "suggestions": [],
                    "ops": nodes_visited,
                    "nodes_visited": nodes_visited,
                    "matched_count": 0,
                    "path": path_trace,
                    "time_ms": round(elapsed_ms, 5),
                }
            node = node.children[ch]
            path_trace.append(
                {"char": ch, "count": node.subtree_count, "found": True}
            )

        if k is not None and k <= self.max_k:
            # O(P) instant read from Top-K cache!
            results = node.top_k[:k]
            work = nodes_visited + len(results)
        else:
            # 'All' mode: DFS through the matching subtree only
            all_matches = []
            dfs_nodes = self._collect_all(node, all_matches)
            all_matches.sort(key=lambda item: (-item[1], item[0]))
            results = all_matches if k is None else all_matches[:k]
            work = nodes_visited + dfs_nodes

        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
        return {
            "suggestions": results,
            "ops": work,
            "nodes_visited": nodes_visited,
            "matched_count": node.subtree_count,
            "path": path_trace,
            "time_ms": round(elapsed_ms, 5),
        }


# ============================================================
# MANAGER: COORDINATES ENGINES, BENCHMARKING & CSV UPLOADS
# ============================================================
class AutocompleteManager:
    def __init__(self, filepath="words.txt", max_k=10):
        self.default_filepath = filepath
        self.max_k = max_k
        self.source_name = "Default corpus (words.txt)"
        self.load_default()

    def _build_from_words(self, words, source_name):
        start = time.perf_counter_ns()
        self.source_name = source_name
        self.total_words = len(words)
        self.word_freqs = dict(words)
        self.linear = LinearSearchEngine(words)
        self.trie = CachedTrieEngine(words, max_k=self.max_k)
        self.build_time_ms = round((time.perf_counter_ns() - start) / 1_000_000, 1)

    def load_default(self):
        words, skipped = load_words_from_file(self.default_filepath)
        self._build_from_words(words, "Default corpus (words.txt)")
        return {"total_words": self.total_words, "skipped": skipped}

    def load_from_csv_text(self, text, filename="Uploaded CSV"):
        words, skipped = parse_word_lines(text.splitlines())
        if not words:
            return {"error": "No valid 'word,popularity' lines found in that file."}
        self._build_from_words(words, filename)
        return {
            "total_words": self.total_words,
            "node_count": self.trie.node_count,
            "build_time_ms": self.build_time_ms,
            "skipped": skipped,
            "source_name": self.source_name,
        }

    def get_info(self):
        return {
            "total_words": self.total_words,
            "node_count": self.trie.node_count,
            "build_time_ms": self.build_time_ms,
            "source_name": self.source_name,
        }

    def search(self, raw_query, k_param="5"):
        if not isinstance(raw_query, str):
            return {"error": "Invalid query."}

        cleaned = raw_query.strip().lower()
        if not cleaned:
            return {"query": "", "suggestions": [], "stats": None}

        if len(cleaned) > 64:
            return {"error": "Query too long (maximum 64 characters)."}

        if not cleaned.isalpha():
            return {"error": "Please enter letters only (a-z)."}

        if str(k_param).lower() == "all":
            k = None
        else:
            try:
                k = max(1, min(int(k_param), self.max_k))
            except ValueError:
                k = 5

        res_linear = self.linear.search(cleaned, k=k)
        res_trie = self.trie.search(cleaned, k=k)

        both_agree = res_linear["suggestions"] == res_trie["suggestions"]

        linear_ops = res_linear["ops"]
        trie_ops = res_trie["ops"]
        work_avoided = (
            round(max(0.0, ((linear_ops - trie_ops) / linear_ops) * 100), 2)
            if linear_ops > 0
            else 0.0
        )

        # Cap displayed rows in 'All' mode so the browser stays instant
        display_limit = 200 if k is None else k
        displayed = res_trie["suggestions"][:display_limit]

        return {
            "query": cleaned,
            "total_words": self.total_words,
            "matched_count": res_trie["matched_count"],
            "showing_count": len(displayed),
            "suggestions": [{"word": w, "freq": f} for w, f in displayed],
            "stats": {
                "linear_ops": linear_ops,
                "linear_ms": res_linear["time_ms"],
                "trie_ops": trie_ops,
                "trie_ms": res_trie["time_ms"],
                "work_avoided_pct": work_avoided,
                "both_agree": both_agree,
                "path": res_trie["path"],
            },
        }

    def add_or_update(self, raw_word, popularity):
        word = str(raw_word).strip().lower()
        if not word or not word.isalpha() or len(word) > 64:
            return {"error": "Enter a valid word (letters a-z only, max 64 chars)."}

        try:
            freq = int(popularity)
            if freq <= 0:
                raise ValueError
        except (ValueError, TypeError):
            return {"error": "Popularity must be a positive whole number."}

        is_new = word not in self.word_freqs
        self.word_freqs[word] = freq
        if is_new:
            self.total_words += 1

        self.linear.add_or_update(word, freq)
        self.trie.add_or_update(word, freq, is_new=is_new)

        return {
            "action": "added" if is_new else "updated",
            "word": word,
            "freq": freq,
            "info": self.get_info(),
        }

    def delete_word(self, raw_word):
        word = str(raw_word).strip().lower()
        if not word or not word.isalpha():
            return {"error": "Enter a valid word to delete (letters a-z only)."}

        if word not in self.word_freqs:
            return {"error": f'"{word}" is not in the word list.'}

        del self.word_freqs[word]
        self.total_words -= 1
        self.linear.delete(word)
        self.trie.delete(word)

        return {
            "action": "deleted",
            "word": word,
            "info": self.get_info(),
        }

    def boost_word(self, raw_word):
        word = str(raw_word).strip().lower()
        if word not in self.word_freqs:
            return {"error": "Word not found."}
        current = self.word_freqs[word]
        bump = max(1, current // 5)  # +20% boost so rank changes are noticeable
        return self.add_or_update(word, current + bump)

    def run_benchmark(self):
        """
        Tests top-5 search performance across 1k, 10k, 50k, and 100k words.
        If the current list is smaller than a target size, pads with generated words.
        """
        sizes = [1_000, 10_000, 50_000, 100_000]
        base_words = sorted(
            self.word_freqs.items(), key=lambda item: (-item[1], item[0])
        )
        existing_set = set(self.word_freqs.keys())

        # Pre-generate extra synthetic words only if needed for small uploaded CSVs
        max_needed = max(sizes)
        padded = list(base_words)
        if len(padded) < max_needed:
            rng = random.Random(42)
            letters = string.ascii_lowercase
            while len(padded) < max_needed:
                length = rng.randint(4, 9)
                fake_word = "".join(rng.choices(letters, k=length))
                if fake_word not in existing_set:
                    existing_set.add(fake_word)
                    padded.append((fake_word, rng.randint(1, 500)))
            padded.sort(key=lambda item: (-item[1], item[0]))

        rows = []
        for size in sizes:
            subset = padded[:size]

            # Build Trie and measure build time
            t0 = time.perf_counter_ns()
            bench_trie = CachedTrieEngine(subset, max_k=5)
            build_ms = round((time.perf_counter_ns() - t0) / 1_000_000, 1)

            bench_linear = LinearSearchEngine(subset)

            # Pick 25 representative 2-to-4 letter prefixes from the subset
            step = max(1, len(subset) // 25)
            prefixes = [
                subset[i][0][: min(3, len(subset[i][0]))]
                for i in range(0, len(subset), step)
            ][:25]

            # Time Linear Search (average over all 25 prefixes)
            t1 = time.perf_counter_ns()
            for p in prefixes:
                bench_linear.search(p, k=5)
            linear_avg_ms = ((time.perf_counter_ns() - t1) / 1_000_000) / len(prefixes)

            # Time Cached Trie (repeat 20x per prefix for accurate microsecond measurement)
            repeats = 20
            t2 = time.perf_counter_ns()
            for _ in range(repeats):
                for p in prefixes:
                    bench_trie.search(p, k=5)
            trie_avg_ms = ((time.perf_counter_ns() - t2) / 1_000_000) / (
                len(prefixes) * repeats
            )

            speedup = round(linear_avg_ms / trie_avg_ms) if trie_avg_ms > 0 else 0

            rows.append(
                {
                    "size": size,
                    "build_ms": build_ms,
                    "linear_ms": round(linear_avg_ms, 5),
                    "trie_ms": round(trie_avg_ms, 6),
                    "speedup": speedup,
                }
            )

        return rows