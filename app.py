import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask, jsonify, send_from_directory
from database import init_db
from routes.projects import projects_bp
from routes.places import places_bp

app = Flask(__name__)

@app.after_request
def add_cors(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,PATCH,DELETE,OPTIONS"
    return response

@app.route("/api/v1/<path:path>", methods=["OPTIONS"])
@app.route("/health", methods=["OPTIONS"])
def handle_options(path=""):
    return "", 204

app.register_blueprint(projects_bp, url_prefix="/api/v1")
app.register_blueprint(places_bp, url_prefix="/api/v1")

@app.errorhandler(400)
def bad_request(e):
    return jsonify({"error": "Bad request.", "details": str(e)}), 400

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Resource not found."}), 404

@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error": "Method not allowed."}), 405

@app.errorhandler(500)
def internal_error(e):
    return jsonify({"error": "Internal server error.", "details": str(e)}), 500

@app.route("/", methods=["GET"])          # ← цей рядок критичний!
def frontend():
    return send_from_directory(os.path.dirname(__file__), "index.html")

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "Traveliz API"}), 200

with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5000)