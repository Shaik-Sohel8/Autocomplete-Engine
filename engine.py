import time


def load_words(filepath="words.txt"):
    """Loads (word, popularity) pairs, cleans them, merges duplicates, and sorts."""
    word_map = {}

    try:
        with open(filepath, "r", encoding="utf-8") as file:
            for line in file:
                parts = line.replace(",", " ").replace("\t", " ").strip().split()
                if len(parts) < 2:
                    continue

                word = parts[0].lower()
                try:
                    freq = int(float(parts[1]))
                except ValueError:
                    continue  # Skip headers or bad numbers

                if not word.isalpha() or freq <= 0:
                    continue

                word_map[word] = word_map.get(word, 0) + freq

    except FileNotFoundError:
        raise FileNotFoundError(
            f"'{filepath}' not found. Run download_data.py first."
        )

    # Sort highest popularity first; break ties alphabetically
    return sorted(word_map.items(), key=lambda item: (-item[1], item[0]))


# ============================================================
# ENGINE 1: LINEAR SEARCH (CHECKS EVERY WORD)
# ============================================================
class LinearSearchEngine:
    def __init__(self, words):
        self.words = list(words)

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


# ============================================================
# ENGINE 2: TOP-K CACHED TRIE
# ============================================================
class TrieNode:
    def __init__(self):
        self.children = {}      # {'a': TrieNode(), 'b': TrieNode(), ...}
        self.is_word = False    # True if a complete word ends here
        self.word = None        # Full word string
        self.freq = 0           # Popularity score
        self.subtree_count = 0  # How many words exist under this letter path
        self.top_k = []         # Cached top-10 (word, freq) pairs


class CachedTrieEngine:
    def __init__(self, words, max_k=10):
        self.root = TrieNode()
        self.max_k = max_k
        self.node_count = 0

        # Words are already sorted highest-popularity first
        for word, freq in words:
            self.insert(word, freq)

    def insert(self, word, freq):
        node = self.root
        node.subtree_count += 1

        for ch in word:
            if ch not in node.children:
                node.children[ch] = TrieNode()
                self.node_count += 1
            node = node.children[ch]
            node.subtree_count += 1

            # Since words arrive most-popular first, the first 10 are the Top 10!
            if len(node.top_k) < self.max_k:
                node.top_k.append((word, freq))

        node.is_word = True
        node.word = word
        node.freq = freq

    def _collect_all(self, node, out):
        """Recursive DFS used only when user selects 'All'."""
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
                    "matched_count": 0,
                    "path": path_trace,
                    "time_ms": round(elapsed_ms, 5),
                }
            node = node.children[ch]
            path_trace.append({"char": ch, "count": node.subtree_count, "found": True})

        if k is not None and k <= self.max_k:
            # Instant O(P) lookup from pre-sorted Top-K cache
            results = node.top_k[:k]
            work = nodes_visited + len(results)
        else:
            # 'All' mode: DFS only inside this prefix's subtree
            all_matches = []
            dfs_nodes = self._collect_all(node, all_matches)
            all_matches.sort(key=lambda item: (-item[1], item[0]))
            results = all_matches
            work = nodes_visited + dfs_nodes

        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
        return {
            "suggestions": results,
            "ops": work,
            "matched_count": node.subtree_count,
            "path": path_trace,
            "time_ms": round(elapsed_ms, 5),
        }


# ============================================================
# MANAGER: CONNECTS BOTH ENGINES & RUNS BENCHMARKS
# ============================================================
class AutocompleteManager:
    def __init__(self, filepath="words.txt", max_k=10):
        start = time.perf_counter_ns()
        self.all_words = load_words(filepath)
        self.total_words = len(self.all_words)
        self.max_k = max_k

        self.linear = LinearSearchEngine(self.all_words)
        self.trie = CachedTrieEngine(self.all_words, max_k=max_k)
        self.build_time_ms = round((time.perf_counter_ns() - start) / 1_000_000, 1)

    def get_info(self):
        return {
            "total_words": self.total_words,
            "node_count": self.trie.node_count,
            "build_time_ms": self.build_time_ms,
        }

    def search(self, raw_query, k_param="5"):
        cleaned = str(raw_query).strip().lower()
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

        # Show up to 200 rows in 'All' mode so the page stays fast
        displayed = res_trie["suggestions"][:200] if k is None else res_trie["suggestions"]

        return {
            "query": cleaned,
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

    def run_benchmark(self):
        """Benchmarks average Top-5 search across 1K, 10K, 50K, and 100K words."""
        rows = []
        test_prefixes = ["a", "ap", "pro", "com", "str", "pyt", "dev", "int", "mar", "uni"]

        for size in [1_000, 10_000, 50_000, 100_000]:
            if size > self.total_words:
                continue

            subset = self.all_words[:size]

            t0 = time.perf_counter_ns()
            bench_trie = CachedTrieEngine(subset, max_k=5)
            build_ms = round((time.perf_counter_ns() - t0) / 1_000_000, 1)

            bench_linear = LinearSearchEngine(subset)

            # Average Linear Search time across the 10 test prefixes
            t1 = time.perf_counter_ns()
            for p in test_prefixes:
                bench_linear.search(p, k=5)
            linear_avg_ms = ((time.perf_counter_ns() - t1) / 1_000_000) / len(test_prefixes)

            # Average Trie time (repeated 20x for accurate microsecond timing)
            repeats = 20
            t2 = time.perf_counter_ns()
            for _ in range(repeats):
                for p in test_prefixes:
                    bench_trie.search(p, k=5)
            trie_avg_ms = ((time.perf_counter_ns() - t2) / 1_000_000) / (
                len(test_prefixes) * repeats
            )

            speedup = round(linear_avg_ms / trie_avg_ms) if trie_avg_ms > 0 else 0
            rows.append({
                "size": size,
                "build_ms": build_ms,
                "linear_ms": round(linear_avg_ms, 5),
                "trie_ms": round(trie_avg_ms, 6),
                "speedup": speedup,
            })

        return rows