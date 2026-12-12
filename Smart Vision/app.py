"""Smart Vision Assistant - Flask entry point.

Run:
    .\\.venv\\Scripts\\python.exe app.py
Then open http://127.0.0.1:5000 (landing page) or http://127.0.0.1:5000/app (the assistant) in Chrome or Edge.
"""

from __future__ import annotations

import logging

from flask import Flask, jsonify, render_template
from werkzeug.exceptions import RequestEntityTooLarge

import config
from backend.api.routes import api


def create_app() -> Flask:
    app = Flask(__name__, template_folder=str(config.TEMPLATES_DIR), static_folder=str(config.STATIC_DIR))
    # Flask rejects bigger requests before reading them (+64 KB for form fields)
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_BYTES + 64 * 1024
    app.register_blueprint(api)

    @app.get("/")
    def index():
        """Landing page: explains the project (scroll-driven, see scrollcraft/builds/sightline)."""
        return render_template("landing.html")

    @app.get("/app")
    def app_page():
        """The assistant itself: camera, buttons, voice. No scroll effects here."""
        return render_template("index.html", disclaimer=config.DISCLAIMER, max_mb=config.MAX_UPLOAD_MB)

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_):
        return jsonify({"ok": False, "error": f"The image is larger than {config.MAX_UPLOAD_MB} MB."}), 413

    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"ok": False, "error": "Not found."}), 404

    @app.errorhandler(Exception)
    def unexpected(exc):
        app.logger.exception("Unexpected error")
        return jsonify({"ok": False, "error": "Internal error. Please try again."}), 500

    return app


def warm_up() -> None:
    """Load models at start so the first button press is fast."""
    import numpy as np

    from backend.vision.detector import get_detector
    from backend.vision.ocr import get_ocr_engine

    dummy = np.full((240, 320, 3), 255, np.uint8)
    for name, fn in (("detector", lambda: get_detector().detect(dummy)),
                     ("ocr", lambda: get_ocr_engine().read(dummy))):
        try:
            fn()
            logging.info("%s ready", name)
        except Exception as exc:  # keep running; the API reports the problem per request
            logging.warning("%s not available: %s", name, exc)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    warm_up()
    create_app().run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
