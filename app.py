from flask import Flask, jsonify, render_template, request
from engine import AutocompleteManager

app = Flask(__name__)

# Load all words into RAM once when the server starts
print("Loading dictionary and building Trie...")
manager = AutocompleteManager("words.txt", max_k=10)
info = manager.get_info()
print(f"Ready! {info['total_words']:,} words in {info['node_count']:,} Trie nodes ({info['build_time_ms']} ms).")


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


@app.route("/api/benchmark", methods=["POST"])
def api_benchmark():
    return jsonify({"rows": manager.run_benchmark()})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)