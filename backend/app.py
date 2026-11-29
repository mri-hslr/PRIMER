from __future__ import annotations

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from api.routes import api_bp
from config import FLASK_DEBUG, FRONTEND_ORIGINS, FRONTEND_STATIC_DIR, HOST, PORT


def create_app() -> Flask:
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_STATIC_DIR),
        static_url_path="",
    )
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    CORS(
        app,
        origins=list(FRONTEND_ORIGINS),
        supports_credentials=False,
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "OPTIONS"],
    )
    app.register_blueprint(api_bp)

    @app.get("/")
    def home():
        index = FRONTEND_STATIC_DIR / "index.html"
        if not index.is_file():
            return jsonify({
                "error": {
                    "code": "FRONTEND_NOT_BUILT",
                    "message": "Build the frontend or run the Vite development server.",
                }
            }), 503
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/<path:route_path>")
    def frontend_routes(route_path: str):
        if route_path.startswith("api/") or "." in route_path.rsplit("/", 1)[-1]:
            return jsonify({"error": {"code": "NOT_FOUND", "message": "Resource not found."}}), 404
        index = FRONTEND_STATIC_DIR / "index.html"
        if not index.is_file():
            return jsonify({"error": {"code": "FRONTEND_NOT_BUILT", "message": "Build the frontend or run the Vite development server."}}), 503
        return send_from_directory(app.static_folder, "index.html")

    @app.errorhandler(404)
    def api_not_found(error):
        if request_path_is_api():
            return jsonify({"error": {"code": "NOT_FOUND", "message": "Resource not found."}}), 404
        return error

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify({"error": {"code": "REQUEST_TOO_LARGE", "message": "The request is too large."}}), 413

    @app.errorhandler(405)
    def method_not_allowed(error):
        if request_path_is_api():
            return jsonify({"error": {"code": "METHOD_NOT_ALLOWED", "message": "Method not allowed."}}), 405
        return error

    return app


def request_path_is_api() -> bool:
    from flask import request
    return request.path.startswith("/api/")


app = create_app()


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=FLASK_DEBUG)
