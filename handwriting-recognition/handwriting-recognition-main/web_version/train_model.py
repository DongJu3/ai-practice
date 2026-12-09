# Created: 2026-12-09 18:40
"""Train the MNIST CNN once and save it to models/mnist_cnn.keras.

Run it by hand (needs TensorFlow, takes a few minutes):
    python train_model.py
The app and the tests never call this script.
"""
import numpy as np
from tensorflow import keras

from model import MODEL_PATH, build_model

EPOCHS = 8
BATCH_SIZE = 128


def main():
    (x_train, y_train), (x_test, y_test) = keras.datasets.mnist.load_data()
    x_train = np.expand_dims(x_train.astype("float32") / 255.0, -1)
    x_test = np.expand_dims(x_test.astype("float32") / 255.0, -1)

    model = build_model()
    model.fit(x_train, y_train, batch_size=BATCH_SIZE, epochs=EPOCHS, validation_split=0.1, verbose=2)

    _, accuracy = model.evaluate(x_test, y_test, verbose=0)
    print(f"Test accuracy: {accuracy:.4f}")

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    model.save(MODEL_PATH)
    print(f"Saved model to {MODEL_PATH}")


if __name__ == "__main__":
    main()
