import time


def load_words(filepath="words.txt", limit=None):
    """
    Loads (word, frequency) pairs safely from a text/CSV file.
    Skips broken lines, lowercases words, and merges duplicates.
    """
    word_map = {}

    try:
        with open(filepath, "r", encoding="utf-8") as file:
            for line in file:
                parts = line.replace(",", " ").strip().split()
                if len(parts) < 2:
                    continue

                word = parts[0].lower()
                try:
                    freq = int(parts[1])
                except ValueError:
                    continue

                if not word.isalpha() or freq <= 0:
                    continue

                word_map[word] = word_map.get(word, 0) + freq

    except FileNotFoundError:
        raise FileNotFoundError(
            f"Dataset '{filepath}' not found. Run download_data.py first."
        )

    # Highest popularity first, alphabetical tie-break
    words = sorted(word_map.items(), key=lambda item: (-item[1], item[0]))
    if limit is not None:
        words = words[:limit]

    return words


# ============================================================
# ENGINE 1: LINEAR SEARCH (BRUTE FORCE BASELINE)
# Complexity: O(N + M log M) — checks every word on every keystroke
# ============================================================
class LinearSearchEngine:
    def __init__(self, words):
        self.words = list(words)

    def search(self, prefix, k=10):
        start = time.perf_counter_ns()
        ops = 0
        matches = []

        for word, freq in self.words:
            ops += 1
            if word.startswith(prefix):
                matches.append((word, freq))

        matches.sort(key=lambda item: (-item[1], item[0]))
        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000

        return {
            "suggestions": matches[:k],
            "ops": ops,
            "matched_count": len(matches),
            "time_ms": round(elapsed_ms, 4),
        }

    def add_or_update(self, word, new_freq):
        for i, (w, _) in enumerate(self.words):
            if w == word:
                self.words[i] = (word, new_freq)
                return
        self.words.append((word, new_freq))


# ============================================================
# ENGINE 2: BINARY SEARCH (FIRST & LAST OCCURRENCE)
# Complexity: O(log N + M log M) — jumps directly to prefix range
# ============================================================
class BinarySearchEngine:
    def __init__(self, words):
        self.sorted_words = sorted(words, key=lambda item: item[0])

    def _find_first(self, prefix):
        low, high = 0, len(self.sorted_words) - 1
        ans = -1
        ops = 0

        while low <= high:
            ops += 1
            mid = (low + high) // 2
            word = self.sorted_words[mid][0]

            if word.startswith(prefix):
                ans = mid
                high = mid - 1  # Keep searching left for FIRST match
            elif word < prefix:
                low = mid + 1
            else:
                high = mid - 1

        return ans, ops

    def _find_last(self, prefix):
        low, high = 0, len(self.sorted_words) - 1
        ans = -1
        ops = 0

        while low <= high:
            ops += 1
            mid = (low + high) // 2
            word = self.sorted_words[mid][0]

            if word.startswith(prefix):
                ans = mid
                low = mid + 1   # Keep searching right for LAST match
            elif word < prefix:
                low = mid + 1
            else:
                high = mid - 1

        return ans, ops

    def search(self, prefix, k=10):
        start = time.perf_counter_ns()

        first, ops1 = self._find_first(prefix)
        if first == -1:
            elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
            return {
                "suggestions": [],
                "ops": ops1,
                "matched_count": 0,
                "time_ms": round(elapsed_ms, 4),
            }

        last, ops2 = self._find_last(prefix)
        matches = self.sorted_words[first : last + 1]
        matches.sort(key=lambda item: (-item[1], item[0]))

        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
        return {
            "suggestions": matches[:k],
            "ops": ops1 + ops2,
            "matched_count": len(matches),
            "time_ms": round(elapsed_ms, 4),
        }

    def add_or_update(self, word, new_freq):
        low, high = 0, len(self.sorted_words) - 1
        while low <= high:
            mid = (low + high) // 2
            if self.sorted_words[mid][0] == word:
                self.sorted_words[mid] = (word, new_freq)
                return
            elif self.sorted_words[mid][0] < word:
                low = mid + 1
            else:
                high = mid - 1
        self.sorted_words.insert(low, (word, new_freq))


# ============================================================
# ENGINE 3: TOP-K CACHED TRIE (YOUR WINNING DATA STRUCTURE)
# Complexity: O(P) — depends ONLY on prefix length, not dataset size!
# ============================================================
class TrieNode:
    def __init__(self):
        self.children = {}  # {'a': TrieNode(), 'b': TrieNode(), ...}
        self.top_k = []     # Cached top-K (word, freq) pairs under this prefix


class CachedTrieEngine:
    def __init__(self, words, max_k=10):
        self.root = TrieNode()
        self.max_k = max_k
        for word, freq in words:
            self.insert(word, freq)

    def _update_top_k(self, node, word, freq):
        # Fast shortcut: if cache is full and new word isn't popular enough, skip
        if len(node.top_k) == self.max_k:
            last_word, last_freq = node.top_k[-1]
            if (-freq, word) >= (-last_freq, last_word):
                return

        node.top_k = [(w, f) for (w, f) in node.top_k if w != word]
        node.top_k.append((word, freq))
        node.top_k.sort(key=lambda item: (-item[1], item[0]))

        if len(node.top_k) > self.max_k:
            node.top_k.pop()

    def insert(self, word, freq):
        node = self.root
        for ch in word:
            if ch not in node.children:
                node.children[ch] = TrieNode()
            node = node.children[ch]
            self._update_top_k(node, word, freq)

    def search(self, prefix, k=10):
        start = time.perf_counter_ns()
        ops = 0
        node = self.root

        for ch in prefix:
            ops += 1
            if ch not in node.children:
                elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
                return {
                    "suggestions": [],
                    "ops": ops,
                    "time_ms": round(elapsed_ms, 4),
                }
            node = node.children[ch]

        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
        return {
            "suggestions": node.top_k[:k],
            "ops": ops,
            "time_ms": round(elapsed_ms, 4),
        }


# ============================================================
# MANAGER: COORDINATES ALL 3 ENGINES & CALCULATES WORK SAVED
# ============================================================
class AutocompleteManager:
    def __init__(self, filepath="words.txt", limit=None, max_k=10):
        self.filepath = filepath
        self.max_k = max_k
        self.load_scale(limit)

    def load_scale(self, limit):
        start = time.perf_counter_ns()
        words = load_words(self.filepath, limit=limit)
        self.total_words = len(words)
        self.word_freqs = dict(words)

        self.linear = LinearSearchEngine(words)
        self.binary = BinarySearchEngine(words)
        self.trie = CachedTrieEngine(words, max_k=self.max_k)

        self.build_time_ms = round((time.perf_counter_ns() - start) / 1_000_000, 1)

    def search(self, raw_query, k=10):
        if not isinstance(raw_query, str):
            return {"error": "Invalid query format."}

        cleaned = raw_query.strip().lower()
        if not cleaned:
            return {"query": "", "suggestions": [], "stats": None}

        if len(cleaned) > 64:
            return {"error": "Query too long (maximum 64 characters)."}

        if not cleaned.isalpha():
            return {"error": "Please enter alphabetic letters only (a-z)."}

        k = max(1, min(k, self.max_k))

        res_linear = self.linear.search(cleaned, k)
        res_binary = self.binary.search(cleaned, k)
        res_trie = self.trie.search(cleaned, k)

        linear_ops = res_linear["ops"]
        trie_ops = res_trie["ops"]
        work_saved_pct = (
            round(((linear_ops - trie_ops) / linear_ops) * 100, 4)
            if linear_ops > 0
            else 0
        )
        speedup = (
            round(res_linear["time_ms"] / res_trie["time_ms"], 1)
            if res_trie["time_ms"] > 0
            else 0
        )

        return {
            "query": cleaned,
            "total_words": self.total_words,
            "suggestions": [
                {"word": w, "freq": f} for w, f in res_trie["suggestions"]
            ],
            "stats": {
                "linear": res_linear,
                "binary": res_binary,
                "trie": res_trie,
                "work_saved_pct": work_saved_pct,
                "ops_saved": linear_ops - trie_ops,
                "speedup": speedup,
            },
        }

    def boost_word(self, word, amount=100_000):
        word = word.strip().lower()
        if not word or not word.isalpha():
            return {"error": "Word must contain letters only (a-z)."}

        new_freq = self.word_freqs.get(word, 0) + amount
        is_new = word not in self.word_freqs
        self.word_freqs[word] = new_freq
        if is_new:
            self.total_words += 1

        self.linear.add_or_update(word, new_freq)
        self.binary.add_or_update(word, new_freq)
        self.trie.insert(word, new_freq)

        return {
            "word": word,
            "new_freq": new_freq,
            "is_new": is_new,
            "total_words": self.total_words,
        }


# ============================================================
# QUICK TERMINAL TEST
# ============================================================
if __name__ == "__main__":
    print("Loading ALL words into all 3 engines (takes ~3 seconds)...")
    manager = AutocompleteManager("words.txt", limit=None)
    print(f"Loaded {manager.total_words:,} words in {manager.build_time_ms} ms!\n")

    for test_prefix in ["a", "ap", "pyth", "zzzzx"]:
        result = manager.search(test_prefix, k=5)
        s = result["stats"]
        top_words = [item["word"] for item in result["suggestions"]]

        assert (
            s["linear"]["suggestions"]
            == s["binary"]["suggestions"]
            == s["trie"]["suggestions"]
        ), f"Mismatch on '{test_prefix}'!"

        print(f"Query: '{test_prefix}' -> Top 5: {top_words}")
        print(f"  Linear Search : {s['linear']['ops']:>7,} checks | {s['linear']['time_ms']} ms")
        print(f"  Binary Search : {s['binary']['ops']:>7,} checks | {s['binary']['time_ms']} ms (sorted {s['binary']['matched_count']:,} matches)")
        print(f"  Cached Trie   : {s['trie']['ops']:>7,} hops   | {s['trie']['time_ms']} ms  --> {s['work_saved_pct']}% work saved!\n")