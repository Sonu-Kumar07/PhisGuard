"""
PhisGuard Deep Learning Models
================================
Implements LSTM and CNN-based phishing classifiers using Keras/TensorFlow.
Designed to capture sequential and local text patterns that traditional
ML models may miss.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from phisguard.config import CONFIG
from phisguard.utils import get_logger

logger = get_logger(__name__)

# Suppress TF info logs
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")


class TextTokenizer:
    """Simple word-level tokenizer for deep learning models."""

    def __init__(self, max_vocab: int = 50_000, max_len: int = 500):
        self.max_vocab = max_vocab
        self.max_len = max_len
        self.word2idx: Dict[str, int] = {"<PAD>": 0, "<UNK>": 1}
        self.idx2word: Dict[int, str] = {0: "<PAD>", 1: "<UNK>"}
        self._fitted = False

    def fit(self, texts: List[str]) -> "TextTokenizer":
        """Build vocabulary from corpus."""
        from collections import Counter
        word_counts: Counter = Counter()
        for text in texts:
            word_counts.update(text.lower().split())

        # Keep top N-2 words (reserve 0=PAD, 1=UNK)
        for word, _ in word_counts.most_common(self.max_vocab - 2):
            idx = len(self.word2idx)
            self.word2idx[word] = idx
            self.idx2word[idx] = word

        self._fitted = True
        logger.info(f"Tokenizer vocabulary: {len(self.word2idx):,} tokens")
        return self

    def texts_to_sequences(self, texts: List[str]) -> List[List[int]]:
        """Convert texts to padded integer sequences."""
        sequences = []
        for text in texts:
            seq = [
                self.word2idx.get(w, 1)   # 1 = <UNK>
                for w in text.lower().split()
            ]
            sequences.append(seq)
        return sequences

    def pad_sequences(self, sequences: List[List[int]]) -> np.ndarray:
        """Pad/truncate sequences to max_len."""
        padded = np.zeros((len(sequences), self.max_len), dtype=np.int32)
        for i, seq in enumerate(sequences):
            length = min(len(seq), self.max_len)
            padded[i, :length] = seq[:length]
        return padded

    def encode(self, texts: List[str]) -> np.ndarray:
        """Fit → tokenize → pad in one step (for inference)."""
        seqs = self.texts_to_sequences(texts)
        return self.pad_sequences(seqs)

    @property
    def vocab_size(self) -> int:
        return len(self.word2idx)


class LSTMClassifier:
    """
    Bidirectional LSTM for phishing email classification.
    Architecture: Embedding → BiLSTM × 2 → Dropout → Dense
    """

    MODEL_NAME = "lstm_classifier"

    def __init__(self, config=None, model_dir: Path = None):
        self.cfg = config or CONFIG.deep_learning
        self.model_dir = model_dir or CONFIG.models_dir
        self.tokenizer = TextTokenizer(self.cfg.max_vocab_size, self.cfg.max_sequence_length)
        self._model = None
        self._history = None

    @property
    def model_path(self) -> Path:
        return self.model_dir / f"{self.MODEL_NAME}.keras"

    def build(self) -> "LSTMClassifier":
        """Build the Keras LSTM model."""
        try:
            import tensorflow as tf
            from tensorflow.keras import layers, models, optimizers, regularizers

            vocab_size = self.tokenizer.vocab_size
            embed_dim = self.cfg.embedding_dim
            lstm_units = self.cfg.lstm_units
            dropout = self.cfg.dropout_rate
            seq_len = self.cfg.max_sequence_length

            inp = layers.Input(shape=(seq_len,), name="input_ids")
            x = layers.Embedding(vocab_size, embed_dim, mask_zero=True,
                                 name="embedding")(inp)
            x = layers.SpatialDropout1D(dropout)(x)

            # Stacked Bidirectional LSTMs
            for i in range(self.cfg.lstm_layers - 1):
                x = layers.Bidirectional(
                    layers.LSTM(lstm_units, return_sequences=True,
                                recurrent_dropout=0.1),
                    name=f"bilstm_{i+1}"
                )(x)
                x = layers.BatchNormalization()(x)

            x = layers.Bidirectional(
                layers.LSTM(lstm_units // 2, return_sequences=False),
                name="bilstm_final"
            )(x)
            x = layers.Dropout(dropout)(x)
            x = layers.Dense(64, activation="relu",
                             kernel_regularizer=regularizers.l2(1e-4))(x)
            x = layers.Dropout(dropout / 2)(x)
            out = layers.Dense(1, activation="sigmoid", name="output")(x)

            self._model = models.Model(inp, out, name="PhisGuard_LSTM")
            self._model.compile(
                optimizer=optimizers.Adam(self.cfg.learning_rate),
                loss="binary_crossentropy",
                metrics=["accuracy",
                         tf.keras.metrics.AUC(name="auc"),
                         tf.keras.metrics.Precision(name="precision"),
                         tf.keras.metrics.Recall(name="recall")],
            )
            logger.info(f"Built LSTM model — {self._model.count_params():,} parameters")
        except ImportError:
            logger.error("TensorFlow not installed. Run: pip install tensorflow")
            raise
        return self

    def train(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray = None,
        y_val: np.ndarray = None,
    ) -> Dict:
        """Fit the LSTM model and return training history."""
        try:
            from tensorflow.keras.callbacks import (
                EarlyStopping,
                ModelCheckpoint,
                ReduceLROnPlateau,
            )
        except ImportError:
            logger.error("TensorFlow not installed")
            raise

        callbacks = [
            EarlyStopping(
                monitor="val_loss" if X_val is not None else "loss",
                patience=self.cfg.early_stopping_patience,
                restore_best_weights=True,
                verbose=1,
            ),
            ReduceLROnPlateau(
                monitor="val_loss" if X_val is not None else "loss",
                factor=0.5,
                patience=self.cfg.reduce_lr_patience,
                verbose=1,
            ),
        ]

        val_data = (X_val, y_val) if X_val is not None else None

        self._history = self._model.fit(
            X_train, y_train,
            batch_size=self.cfg.batch_size,
            epochs=self.cfg.epochs,
            validation_data=val_data,
            validation_split=self.cfg.validation_split if val_data is None else 0.0,
            callbacks=callbacks,
            verbose=1,
        )

        return self._history.history

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Return probability scores for phishing class."""
        if self._model is None:
            raise RuntimeError("Model not built or loaded")
        proba = self._model.predict(X, verbose=0).flatten()
        return np.column_stack([1 - proba, proba])

    def save(self) -> None:
        """Save model weights and architecture."""
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self._model.save(self.model_path)
        logger.info(f"Saved LSTM model → {self.model_path}")

    def load(self) -> "LSTMClassifier":
        """Load saved model."""
        try:
            import tensorflow as tf
            self._model = tf.keras.models.load_model(self.model_path)
            logger.info(f"Loaded LSTM model ← {self.model_path}")
        except Exception as e:
            logger.error(f"Failed to load LSTM model: {e}")
            raise
        return self


class CNNClassifier:
    """
    Text CNN (Kim 2014) for phishing classification.
    Architecture: Embedding → Parallel Conv1D (multiple kernel sizes)
                  → GlobalMaxPool → Dropout → Dense
    """

    MODEL_NAME = "cnn_classifier"

    def __init__(self, config=None, model_dir: Path = None):
        self.cfg = config or CONFIG.deep_learning
        self.model_dir = model_dir or CONFIG.models_dir
        self.tokenizer = TextTokenizer(self.cfg.max_vocab_size, self.cfg.max_sequence_length)
        self._model = None
        self._history = None

    @property
    def model_path(self) -> Path:
        return self.model_dir / f"{self.MODEL_NAME}.keras"

    def build(self) -> "CNNClassifier":
        """Build the Text-CNN model with multiple filter sizes."""
        try:
            import tensorflow as tf
            from tensorflow.keras import layers, models, optimizers, regularizers

            vocab_size = self.tokenizer.vocab_size
            embed_dim = self.cfg.embedding_dim
            seq_len = self.cfg.max_sequence_length
            dropout = self.cfg.dropout_rate
            n_filters = self.cfg.cnn_filters
            kernel_sizes = self.cfg.cnn_kernel_sizes

            inp = layers.Input(shape=(seq_len,), name="input_ids")
            x = layers.Embedding(vocab_size, embed_dim, name="embedding")(inp)
            x = layers.SpatialDropout1D(dropout / 2)(x)

            # Parallel convolution branches
            branches = []
            for ks in kernel_sizes:
                conv = layers.Conv1D(
                    filters=n_filters,
                    kernel_size=ks,
                    activation="relu",
                    padding="same",
                    name=f"conv_k{ks}",
                )(x)
                pool = layers.GlobalMaxPooling1D(name=f"pool_k{ks}")(conv)
                branches.append(pool)

            merged = layers.Concatenate(name="concat")(branches) if len(branches) > 1 else branches[0]
            x = layers.Dropout(dropout)(merged)
            x = layers.Dense(128, activation="relu",
                             kernel_regularizer=regularizers.l2(1e-4))(x)
            x = layers.Dropout(dropout / 2)(x)
            out = layers.Dense(1, activation="sigmoid", name="output")(x)

            self._model = models.Model(inp, out, name="PhisGuard_CNN")
            self._model.compile(
                optimizer=optimizers.Adam(self.cfg.learning_rate),
                loss="binary_crossentropy",
                metrics=["accuracy",
                         tf.keras.metrics.AUC(name="auc"),
                         tf.keras.metrics.Precision(name="precision"),
                         tf.keras.metrics.Recall(name="recall")],
            )
            logger.info(f"Built CNN model — {self._model.count_params():,} parameters")
        except ImportError:
            logger.error("TensorFlow not installed. Run: pip install tensorflow")
            raise
        return self

    def train(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray = None,
        y_val: np.ndarray = None,
    ) -> Dict:
        """Train the CNN model."""
        try:
            from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau
        except ImportError:
            raise

        callbacks = [
            EarlyStopping(
                monitor="val_loss" if X_val is not None else "loss",
                patience=self.cfg.early_stopping_patience,
                restore_best_weights=True,
                verbose=1,
            ),
            ReduceLROnPlateau(factor=0.5, patience=self.cfg.reduce_lr_patience, verbose=1),
        ]

        val_data = (X_val, y_val) if X_val is not None else None

        self._history = self._model.fit(
            X_train, y_train,
            batch_size=self.cfg.batch_size,
            epochs=self.cfg.epochs,
            validation_data=val_data,
            validation_split=self.cfg.validation_split if val_data is None else 0.0,
            callbacks=callbacks,
            verbose=1,
        )
        return self._history.history

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        if self._model is None:
            raise RuntimeError("CNN model not built or loaded")
        proba = self._model.predict(X, verbose=0).flatten()
        return np.column_stack([1 - proba, proba])

    def save(self) -> None:
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self._model.save(self.model_path)
        logger.info(f"Saved CNN model → {self.model_path}")

    def load(self) -> "CNNClassifier":
        try:
            import tensorflow as tf
            self._model = tf.keras.models.load_model(self.model_path)
            logger.info(f"Loaded CNN model ← {self.model_path}")
        except Exception as e:
            logger.error(f"Failed to load CNN model: {e}")
            raise
        return self
