"""Web Scraper Muse - Flask server. Run: pip install -r requirements.txt && python app.py"""
from flask import Flask, request, jsonify, send_from_directory
from scraper import search, scrape_url, detect_mode

app = Flask(__name__, static_folder="static")

@app.route("/")
def home():
    return send_from_directory("static", "index.html")

@app.route("/api/search")
def api_search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"error": "লিখে দাও কি খুঁজতে চাও / type what to find"}), 400
    try:
        limit = max(1, min(20, int(request.args.get("limit", 10))))
    except ValueError:
        limit = 10
    try:
        return jsonify(search(q, limit))
    except Exception as e:
        return jsonify({"error": f"খুঁজতে গিয়ে সমস্যা হয়েছে: {e}", "mode": detect_mode(q)}), 502

@app.route("/api/scrape")
def api_scrape():
    url = request.args.get("url", "").strip()
    if not url.startswith("http"):
        return jsonify({"error": "সঠিক লিঙ্ক দাও (http দিয়ে শুরু)"}), 400
    try:
        return jsonify(scrape_url(url))
    except Exception as e:
        return jsonify({"error": f"পেজটা খোলা যায়নি (লগইন / ক্যাপচা / ব্লক হতে পারে): {e}"}), 502

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
