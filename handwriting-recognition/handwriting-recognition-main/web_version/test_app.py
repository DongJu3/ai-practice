# Created: 2026-12-09 18:40
"""Offline tests for preprocess.py and the Flask /predict API.

No TensorFlow, no training and no network: a fake model object stands in for the CNN.
Run:  python -m unittest test_app -v
"""
import base64
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image, ImageDraw

import app as web_app
import preprocess

HERE = Path(__file__).resolve().parent


# ---------- helpers ----------

def to_data_url(img, fmt="PNG"):
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def canvas_with(draw_fn, size=280, mode="RGB", background=(255, 255, 255)):
    img = Image.new(mode, (size, size), background)
    draw_fn(ImageDraw.Draw(img))
    return img


def vertical_line(d, x=140, y0=40, y1=240, width=16, fill=(0, 0, 0)):
    d.line([(x, y0), (x, y1)], fill=fill, width=width)


class FakeModel:
    """Stands in for the Keras model: records inputs, returns a fixed probability row."""

    def __init__(self, probabilities=None):
        self.probabilities = probabilities if probabilities is not None else [0.01] * 10
        self.calls = []

    def predict(self, batch, verbose=0):
        self.calls.append((batch.copy(), verbose))
        return np.array([self.probabilities], dtype=np.float32)


def probs_for(digit, confidence=0.9):
    rest = (1.0 - confidence) / 9
    return [confidence if i == digit else rest for i in range(10)]


# ---------- preprocess ----------

class PreprocessTests(unittest.TestCase):
    def test_output_shape_dtype_and_range(self):
        out = preprocess.preprocess(canvas_with(vertical_line))
        self.assertEqual(out.shape, (1, 28, 28, 1))
        self.assertEqual(out.dtype, np.float32)
        self.assertGreaterEqual(float(out.min()), 0.0)
        self.assertLessEqual(float(out.max()), 1.0)
        self.assertGreater(float(out.max()), 0.5)

    def test_ink_is_bright_on_dark_background(self):
        out = preprocess.preprocess(canvas_with(vertical_line))[0, :, :, 0]
        self.assertEqual(float(out[0, 0]), 0.0)
        self.assertEqual(float(out[27, 27]), 0.0)
        self.assertGreater(float(out[14, 14]), 0.5)

    def test_small_off_center_digit_is_recentered_and_scaled(self):
        def corner_ring(d):
            d.ellipse([10, 10, 60, 60], outline=(0, 0, 0), width=8)
        out = preprocess.preprocess(canvas_with(corner_ring))[0, :, :, 0]
        ys, xs = np.nonzero(out > 0.1)
        self.assertGreaterEqual(len(ys), 1)
        # digit spans about 20 px and sits in the middle of the 28x28 frame
        self.assertTrue(18 <= ys.max() - ys.min() + 1 <= 22)
        total = out.sum()
        cy = (out.sum(axis=1) * np.arange(28)).sum() / total
        cx = (out.sum(axis=0) * np.arange(28)).sum() / total
        self.assertAlmostEqual(cy, 13.5, delta=1.5)
        self.assertAlmostEqual(cx, 13.5, delta=1.5)

    def test_thin_tall_line_keeps_aspect_ratio(self):
        out = preprocess.preprocess(canvas_with(lambda d: vertical_line(d, width=10)))[0, :, :, 0]
        ys, xs = np.nonzero(out > 0.1)
        self.assertTrue(18 <= ys.max() - ys.min() + 1 <= 22)   # long side -> 20 px
        self.assertLess(xs.max() - xs.min() + 1, 8)            # short side stays narrow

    def test_blank_canvas_is_rejected(self):
        with self.assertRaises(preprocess.ImageError) as ctx:
            preprocess.preprocess(Image.new("RGB", (280, 280), "white"))
        self.assertEqual(ctx.exception.code, "empty")

    def test_tiny_speck_and_faint_gray_count_as_empty(self):
        speck = canvas_with(lambda d: d.point((100, 100), fill=(0, 0, 0)))
        with self.assertRaises(preprocess.ImageError):
            preprocess.preprocess(speck)
        faint = canvas_with(lambda d: vertical_line(d, fill=(245, 245, 245)))
        with self.assertRaises(preprocess.ImageError):
            preprocess.preprocess(faint)

    def test_transparent_png_is_treated_as_white_paper(self):
        opaque = preprocess.preprocess(canvas_with(vertical_line))

        def line_rgba(d):
            d.line([(140, 40), (140, 240)], fill=(0, 0, 0, 255), width=16)
        transparent = Image.new("RGBA", (280, 280), (0, 0, 0, 0))
        line_rgba(ImageDraw.Draw(transparent))
        np.testing.assert_allclose(preprocess.preprocess(transparent), opaque, atol=0.02)

    def test_grayscale_mode_image_works(self):
        img = Image.new("L", (280, 280), 255)
        ImageDraw.Draw(img).line([(140, 40), (140, 240)], fill=0, width=16)
        self.assertEqual(preprocess.preprocess(img).shape, (1, 28, 28, 1))


class DecodeTests(unittest.TestCase):
    def assertCode(self, value, code):
        with self.assertRaises(preprocess.ImageError) as ctx:
            preprocess.decode_data_url(value)
        self.assertEqual(ctx.exception.code, code)

    def test_valid_png_round_trip(self):
        img = preprocess.decode_data_url(to_data_url(canvas_with(vertical_line)))
        self.assertEqual(img.size, (280, 280))

    def test_non_string_and_wrong_prefix(self):
        for bad in (None, 123, ["x"], {}, "", "hello", "data:text/plain;base64,aGk=", "http://example.com/a.png"):
            self.assertCode(bad, "bad_format")

    def test_jpeg_prefix_is_rejected(self):
        self.assertCode(to_data_url(Image.new("RGB", (64, 64), "white"), "JPEG"), "bad_format")

    def test_bad_base64(self):
        self.assertCode(preprocess.DATA_URL_PREFIX + "!!!not base64!!!", "bad_format")

    def test_valid_base64_but_not_an_image(self):
        payload = base64.b64encode(b"just some text").decode("ascii")
        self.assertCode(preprocess.DATA_URL_PREFIX + payload, "bad_image")

    def test_jpeg_bytes_under_png_prefix(self):
        buf = io.BytesIO()
        Image.new("RGB", (64, 64), "white").save(buf, format="JPEG")
        payload = base64.b64encode(buf.getvalue()).decode("ascii")
        self.assertCode(preprocess.DATA_URL_PREFIX + payload, "bad_image")

    def test_truncated_png(self):
        buf = io.BytesIO()
        Image.new("RGB", (280, 280), "white").save(buf, format="PNG")
        payload = base64.b64encode(buf.getvalue()[:60]).decode("ascii")
        self.assertCode(preprocess.DATA_URL_PREFIX + payload, "bad_image")

    def test_too_large_string(self):
        self.assertCode(preprocess.DATA_URL_PREFIX + "A" * (preprocess.MAX_DATA_URL_CHARS + 1), "too_large")

    def test_image_size_limits(self):
        self.assertCode(to_data_url(Image.new("RGB", (4, 4), "white")), "bad_size")
        self.assertCode(to_data_url(Image.new("RGB", (2000, 2000), "white")), "bad_size")


# ---------- API ----------

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.model = FakeModel(probs_for(7, 0.93))
        self.client = web_app.create_app(model=self.model).test_client()
        self.good = to_data_url(canvas_with(vertical_line))

    def post(self, body, **kwargs):
        return self.client.post("/predict", json=body, **kwargs)

    def test_index_page_is_served_in_korean(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        self.assertIn("손글씨 인식", text)
        self.assertIn("Recognize", text)
        self.assertIn("Clear", text)
        response.close()

    def test_predict_returns_digit_confidence_and_probabilities(self):
        response = self.post({"image": self.good})
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["digit"], 7)
        self.assertAlmostEqual(data["confidence"], 0.93, places=3)
        self.assertEqual(len(data["probabilities"]), 10)
        self.assertEqual(set(data), {"digit", "confidence", "probabilities"})

    def test_model_receives_a_preprocessed_batch(self):
        self.post({"image": self.good})
        self.assertEqual(len(self.model.calls), 1)
        batch, verbose = self.model.calls[0]
        self.assertEqual(batch.shape, (1, 28, 28, 1))
        self.assertEqual(batch.dtype, np.float32)
        self.assertEqual(verbose, 0)

    def test_every_digit_is_reported_correctly(self):
        for digit in range(10):
            client = web_app.create_app(model=FakeModel(probs_for(digit))).test_client()
            self.assertEqual(client.post("/predict", json={"image": self.good}).get_json()["digit"], digit)

    def test_empty_canvas_is_400_and_model_not_called(self):
        blank = to_data_url(Image.new("RGB", (280, 280), "white"))
        response = self.post({"image": blank})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"], "empty")
        self.assertIn("그려", response.get_json()["message"])
        self.assertEqual(self.model.calls, [])

    def test_bad_requests(self):
        cases = [
            self.client.post("/predict", data="not json", content_type="application/json"),
            self.client.post("/predict", data="plain text", content_type="text/plain"),
            self.post([1, 2, 3]),
            self.post({}),
            self.post({"picture": self.good}),
        ]
        for response in cases:
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.get_json()["error"], "bad_request")
        self.assertEqual(self.model.calls, [])

    def test_bad_image_values_are_400(self):
        for value in (None, 5, "x", "data:image/png;base64,AAAA"):
            response = self.post({"image": value})
            self.assertEqual(response.status_code, 400, value)
            self.assertIn(response.get_json()["error"], {"bad_format", "bad_image"})

    def test_oversized_body_is_413_json(self):
        response = self.client.post("/predict", data=b"x" * (web_app.MAX_REQUEST_BYTES + 1),
                                    content_type="application/json")
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.get_json()["error"], "too_large")

    def test_get_predict_is_405(self):
        self.assertEqual(self.client.get("/predict").status_code, 405)

    def test_status_reports_model_ready(self):
        self.assertTrue(self.client.get("/status").get_json()["model_ready"])

    def test_missing_model_file_is_503_with_a_helpful_message(self):
        missing = Path(tempfile.gettempdir()) / "definitely-missing-model.keras"
        client = web_app.create_app(model=None, model_path=missing).test_client()
        self.assertFalse(client.get("/status").get_json()["model_ready"])
        response = client.post("/predict", json={"image": self.good})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["error"], "no_model")
        self.assertIn("train_model.py", response.get_json()["message"])

    def test_model_file_is_loaded_lazily_and_only_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.keras"
            path.write_bytes(b"placeholder")
            fake = FakeModel(probs_for(3))
            with mock.patch("model.load_model", return_value=fake) as loader:
                client = web_app.create_app(model=None, model_path=path).test_client()
                self.assertEqual(loader.call_count, 0)           # nothing loaded at startup
                self.assertEqual(client.post("/predict", json={"image": self.good}).get_json()["digit"], 3)
                client.post("/predict", json={"image": self.good})
                self.assertEqual(loader.call_count, 1)

    def test_failed_model_load_is_not_retried_and_leaks_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.keras"
            path.write_bytes(b"placeholder")
            with mock.patch("model.load_model", side_effect=RuntimeError("secret-detail C:/private")) as loader:
                client = web_app.create_app(model=None, model_path=path).test_client()
                with self.assertLogs("handwriting-web", level="ERROR") as logs:
                    first = client.post("/predict", json={"image": self.good})
                second = client.post("/predict", json={"image": self.good})
                self.assertEqual(first.status_code, 503)
                self.assertEqual(second.status_code, 503)
                self.assertEqual(loader.call_count, 1)
                self.assertNotIn("secret-detail", first.get_data(as_text=True))
                self.assertNotIn("secret-detail", "\n".join(logs.output))
                self.assertIn("RuntimeError", "\n".join(logs.output))

    def test_model_exception_gives_generic_500(self):
        class Broken:
            def predict(self, batch, verbose=0):
                raise RuntimeError("secret-detail C:/private")
        client = web_app.create_app(model=Broken()).test_client()
        with self.assertLogs("handwriting-web", level="ERROR") as logs:
            response = client.post("/predict", json={"image": self.good})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.get_json()["error"], "server_error")
        self.assertNotIn("secret-detail", response.get_data(as_text=True))
        self.assertNotIn("secret-detail", "\n".join(logs.output))

    def test_malformed_model_output_gives_500(self):
        for bad in ([0.5] * 3, [float("nan")] * 10, [float("inf")] + [0.0] * 9):
            client = web_app.create_app(model=FakeModel(bad)).test_client()
            with self.assertLogs("handwriting-web", level="ERROR"):
                response = client.post("/predict", json={"image": self.good})
            self.assertEqual(response.status_code, 500, bad)

    def test_importing_the_app_does_not_import_tensorflow(self):
        code = "import sys, app; print('tensorflow' in sys.modules)"
        result = subprocess.run([sys.executable, "-c", code], cwd=HERE, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "False")


if __name__ == "__main__":
    unittest.main()
