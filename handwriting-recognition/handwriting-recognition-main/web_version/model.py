# Created: 2026-12-09 18:40
"""MNIST CNN definition and loading.

TensorFlow is imported lazily inside the functions, so importing this module
(and the Flask app) works without TensorFlow installed.
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "mnist_cnn.keras"   # git-ignored; created by train_model.py


def build_model():
    """Same CNN as the desktop version."""
    from tensorflow import keras

    model = keras.Sequential([
        keras.layers.Input(shape=(28, 28, 1)),
        keras.layers.Conv2D(32, (3, 3), activation="relu"),
        keras.layers.MaxPooling2D((2, 2)),
        keras.layers.Conv2D(64, (3, 3), activation="relu"),
        keras.layers.MaxPooling2D((2, 2)),
        keras.layers.Conv2D(64, (3, 3), activation="relu"),
        keras.layers.Flatten(),
        keras.layers.Dense(128, activation="relu"),
        keras.layers.Dropout(0.5),
        keras.layers.Dense(10, activation="softmax"),
    ])
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return model


def load_model(path=MODEL_PATH):
    """Load a trained model file. Raises if TensorFlow or the file is missing."""
    from tensorflow import keras

    return keras.models.load_model(path)
