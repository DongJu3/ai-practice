# Created: 2026-12-09 18:40
"""Image preprocessing for the web version.

Pure numpy + Pillow only (no TensorFlow), so it can be tested offline.
Turns the PNG data URL sent by the browser canvas into the (1, 28, 28, 1)
float32 array that the MNIST CNN expects.
"""
import base64
import binascii
import io

import numpy as np
from PIL import Image, UnidentifiedImageError

DATA_URL_PREFIX = "data:image/png;base64,"
MAX_DATA_URL_CHARS = 2_000_000   # reject absurdly large uploads before decoding
MIN_IMAGE_SIDE = 8
MAX_IMAGE_SIDE = 1024
INK_THRESHOLD = 32               # 0-255 after inversion: darker strokes count as ink
MIN_INK_PIXELS = 20              # fewer ink pixels than this means an empty canvas
TARGET_DIGIT_SIZE = 20           # MNIST digits fit a 20x20 box inside the 28x28 frame
MODEL_SIDE = 28


class ImageError(ValueError):
    """Raised for any unusable image. `code` is a short machine-readable reason."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def decode_data_url(data_url):
    """Decode a `data:image/png;base64,...` string into a Pillow image."""
    if not isinstance(data_url, str) or not data_url.startswith(DATA_URL_PREFIX):
        raise ImageError("bad_format")
    if len(data_url) > MAX_DATA_URL_CHARS:
        raise ImageError("too_large")
    try:
        raw = base64.b64decode(data_url[len(DATA_URL_PREFIX):], validate=True)
    except (binascii.Error, ValueError):
        raise ImageError("bad_format")
    try:
        img = Image.open(io.BytesIO(raw))
        if img.format != "PNG":
            raise ImageError("bad_image")
        width, height = img.size  # known from the header, before any pixel decoding
        if not (MIN_IMAGE_SIDE <= width <= MAX_IMAGE_SIDE and MIN_IMAGE_SIDE <= height <= MAX_IMAGE_SIDE):
            raise ImageError("bad_size")
        img.load()
    except ImageError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ImageError("bad_image")
    return img


def _to_gray_on_white(img):
    """Flatten transparency onto white paper and return an 8-bit grayscale image."""
    rgba = img.convert("RGBA")
    paper = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    paper.alpha_composite(rgba)
    return paper.convert("L")


def preprocess(img):
    """Return a float32 array of shape (1, 28, 28, 1) with values in [0, 1].

    Steps (MNIST style): invert so ink is bright on a dark background, crop to the
    ink bounding box, scale the longer side to 20 px, and place the digit in a
    28x28 frame so that its center of mass sits at the frame center.
    Raises ImageError("empty") when there is (almost) nothing drawn.
    """
    gray = np.asarray(_to_gray_on_white(img), dtype=np.float32)
    ink = 255.0 - gray
    mask = ink > INK_THRESHOLD
    if int(mask.sum()) < MIN_INK_PIXELS:
        raise ImageError("empty")

    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    crop = ink[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]

    height, width = crop.shape
    scale = TARGET_DIGIT_SIZE / max(height, width)
    new_h = max(1, int(round(height * scale)))
    new_w = max(1, int(round(width * scale)))
    resized = np.asarray(
        Image.fromarray(crop.astype(np.uint8)).resize((new_w, new_h), Image.Resampling.LANCZOS),
        dtype=np.float32,
    )

    total = float(resized.sum())
    if total <= 0:  # defensive: resizing can never erase a digit that passed the ink check
        raise ImageError("empty")
    center_y = float((resized.sum(axis=1) * np.arange(new_h)).sum() / total)
    center_x = float((resized.sum(axis=0) * np.arange(new_w)).sum() / total)
    top = int(round(MODEL_SIDE / 2 - center_y))
    left = int(round(MODEL_SIDE / 2 - center_x))
    top = min(max(top, 0), MODEL_SIDE - new_h)
    left = min(max(left, 0), MODEL_SIDE - new_w)

    frame = np.zeros((MODEL_SIDE, MODEL_SIDE), dtype=np.float32)
    frame[top:top + new_h, left:left + new_w] = resized
    return (frame / 255.0).reshape(1, MODEL_SIDE, MODEL_SIDE, 1).astype(np.float32)
