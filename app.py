from flask import Flask, jsonify, render_template, request
from engine import AutocompleteManager

app = Flask(__name__)

# Load default 333,333-word dataset once on startup
print("Starting server and building Trie...")
manager = AutocompleteManager("words.txt", max_k=10)
info = manager.get_info()
print(
    f"Ready! {info['total_words']:,} words in {info['node_count']:,} Trie nodes "
    f"({info['build_time_ms']} ms)."
)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/info", methods=["GET"])
def api_info():
    return jsonify(manager.get_info())


@app.route("/api/search", methods=["GET"])
def api_search():
    query = request.args.get("q", "")
    k_param = request.args.get("k", "5")
    result = manager.search(query, k_param=k_param)
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/word", methods=["POST"])
def api_add_or_update():
    data = request.get_json(silent=True) or {}
    result = manager.add_or_update(data.get("word", ""), data.get("popularity", 100))
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/delete", methods=["POST"])
def api_delete():
    data = request.get_json(silent=True) or {}
    result = manager.delete_word(data.get("word", ""))
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/boost", methods=["POST"])
def api_boost():
    data = request.get_json(silent=True) or {}
    result = manager.boost_word(data.get("word", ""))
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/benchmark", methods=["POST"])
def api_benchmark():
    rows = manager.run_benchmark()
    return jsonify({"rows": rows})


@app.route("/api/upload", methods=["POST"])
def api_upload():
    if "file" not in request.files:
        return jsonify({"error": "No file selected."}), 400

    uploaded = request.files["file"]
    if not uploaded.filename:
        return jsonify({"error": "No file selected."}), 400

    try:
        text = uploaded.read().decode("utf-8", errors="ignore")
    except Exception:
        return jsonify({"error": "Could not read file as UTF-8 text."}), 400

    result = manager.load_from_csv_text(text, filename=uploaded.filename)
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route("/api/reset", methods=["POST"])
def api_reset():
    manager.load_default()
    return jsonify(manager.get_info())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)