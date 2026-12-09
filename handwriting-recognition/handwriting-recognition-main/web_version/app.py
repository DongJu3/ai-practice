# Created: 2026-12-09 18:40
"""Local Flask server for the handwriting recognition web version.

Run:  python app.py   ->  http://127.0.0.1:5002
The browser sends the canvas as a PNG data URL to POST /predict.
User-facing messages are Korean; code and comments are English.
"""
import logging
from pathlib import Path

import numpy as np
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

import preprocess
from model import MODEL_PATH

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MAX_REQUEST_BYTES = 3 * 1024 * 1024
HOST = "127.0.0.1"   # local only
PORT = 5002

log = logging.getLogger("handwriting-web")

MESSAGES = {
    "bad_request": "요청 형식이 올바르지 않아요. 페이지를 새로 고친 뒤 다시 시도해 주세요.",
    "bad_format": "이미지를 읽을 수 없어요. 캔버스를 지우고 다시 그려 주세요.",
    "bad_image": "이미지를 읽을 수 없어요. 캔버스를 지우고 다시 그려 주세요.",
    "bad_size": "이미지 크기가 올바르지 않아요.",
    "too_large": "이미지가 너무 커요.",
    "empty": "아직 아무것도 그리지 않았어요. 0~9 숫자를 그려 주세요.",
    "no_model": "모델 파일이 아직 없어요. 먼저 `python train_model.py`로 학습해 주세요.",
    "server_error": "인식 중에 문제가 생겼어요. 잠시 뒤 다시 시도해 주세요.",
}
STATUS = {
    "bad_request": 400, "bad_format": 400, "bad_image": 400, "bad_size": 400, "empty": 400,
    "too_large": 413, "no_model": 503, "server_error": 500,
}


def error_response(code):
    return jsonify({"error": code, "message": MESSAGES[code]}), STATUS[code]


def create_app(model=None, model_path=MODEL_PATH):
    """App factory. Pass `model` (any object with predict(x, verbose=0)) to skip loading a file."""
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_BYTES
    state = {"model": model, "load_attempted": model is not None}

    def get_model():
        """Load the trained model on first use. Returns None when it is unavailable."""
        if state["model"] is None and not state["load_attempted"]:
            state["load_attempted"] = True
            if Path(model_path).exists():
                try:
                    from model import load_model
                    state["model"] = load_model(model_path)
                except Exception as exc:  # log only the type: messages may contain local paths
                    log.error("model load failed: %s", type(exc).__name__)
        return state["model"]

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_exc):
        return error_response("too_large")

    @app.get("/")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/status")
    def status():
        return jsonify({"model_ready": get_model() is not None})

    @app.post("/predict")
    def predict():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or "image" not in payload:
            return error_response("bad_request")
        try:
            image = preprocess.decode_data_url(payload["image"])
            batch = preprocess.preprocess(image)
        except preprocess.ImageError as exc:
            return error_response(exc.code)

        active_model = get_model()
        if active_model is None:
            return error_response("no_model")
        try:
            probabilities = np.asarray(active_model.predict(batch, verbose=0), dtype=np.float64)[0]
            if probabilities.shape != (10,) or not np.all(np.isfinite(probabilities)):
                raise ValueError("unexpected model output")
        except Exception as exc:
            log.error("predict failed: %s", type(exc).__name__)
            return error_response("server_error")

        digit = int(np.argmax(probabilities))
        return jsonify({
            "digit": digit,
            "confidence": round(float(probabilities[digit]), 4),
            "probabilities": [round(float(p), 4) for p in probabilities],
        })

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    create_app().run(host=HOST, port=PORT, debug=False)
