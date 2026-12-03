from flask import Flask, jsonify, render_template, request
from engine import AutocompleteManager

app = Flask(__name__)

# Load all 333,333 words into RAM ONCE when the server starts
print("Starting server and loading dictionary into all 3 engines...")
manager = AutocompleteManager("words.txt", limit=None, max_k=10)
print(f"Ready! Loaded {manager.total_words:,} words in {manager.build_time_ms} ms.")


# Route 1: Serves your main webpage (templates/index.html)
@app.route("/")
def home():
    return render_template("index.html")


# Route 2: Returns initial engine info (total words, build time) when the page opens
@app.route("/api/info", methods=["GET"])
def info():
    return jsonify({
        "total_words": manager.total_words,
        "build_time_ms": manager.build_time_ms,
        "max_k": manager.max_k,
    })


# Route 3: Main search endpoint -> /api/search?q=ap&k=10
@app.route("/api/search", methods=["GET"])
def search():
    query = request.args.get("q", "")

    # Safely parse 'k' (number of suggestions) so bad URLs never crash the server
    try:
        k = int(request.args.get("k", 10))
    except ValueError:
        k = 10

    result = manager.search(query, k=k)

    # If manager.search caught an input error (like numbers/symbols), return HTTP 400
    if "error" in result:
        return jsonify(result), 400

    return jsonify(result)


# Route 4: Boost a word's popularity when the user clicks a suggestion
@app.route("/api/boost", methods=["POST"])
def boost():
    data = request.get_json(silent=True) or {}
    word = str(data.get("word", "")).strip().lower()

    if not word or not word.isalpha():
        return jsonify({"error": "Word must contain alphabetic letters only."}), 400

    # Boost by 50% of its current score (minimum +1,000,000) so rank changes are visible live
    current_freq = manager.word_freqs.get(word, 0)
    boost_amount = max(1_000_000, current_freq // 2)

    result = manager.boost_word(word, amount=boost_amount)
    return jsonify(result)


# Route 5: Add a brand-new custom word + popularity score live
@app.route("/api/add", methods=["POST"])
def add_word():
    data = request.get_json(silent=True) or {}
    word = str(data.get("word", "")).strip().lower()

    if not word or not word.isalpha() or len(word) > 64:
        return jsonify({"error": "Enter a valid word (letters only, max 64 chars)."}), 400

    try:
        popularity = int(data.get("popularity", 50_000_000))
        if popularity <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Popularity must be a positive whole number."}), 400

    result = manager.boost_word(word, amount=popularity)
    return jsonify(result)


# Route 6: Live Dataset Scale Switcher (10K / 100K / All 333K)
@app.route("/api/scale", methods=["POST"])
def change_scale():
    data = request.get_json(silent=True) or {}
    size = data.get("size")

    # Only allow safe, predefined dataset sizes
    allowed = {
        "10k": 10_000,
        "100k": 100_000,
        "all": None,
    }

    if size not in allowed:
        return jsonify({"error": "Invalid size. Choose '10k', '100k', or 'all'."}), 400

    manager.load_scale(limit=allowed[size])
    return jsonify({
        "size": size,
        "total_words": manager.total_words,
        "build_time_ms": manager.build_time_ms,
    })


if __name__ == "__main__":
    # Using port 5001 because macOS AirPlay often blocks port 5000!
    app.run(host="127.0.0.1", port=5001, debug=False)