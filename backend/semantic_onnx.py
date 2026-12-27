from pathlib import Path

import numpy as np
import onnxruntime as ort
from transformers import AutoTokenizer


BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "onnx_minilm"

tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR))

session = ort.InferenceSession(
    str(MODEL_DIR / "model.onnx"),
    providers=["CPUExecutionProvider"]
)


class ONNXSentenceEncoder:

    def encode(
        self,
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False
    ):
        if isinstance(texts, str):
            texts = [texts]

        inputs = tokenizer(
            texts,
            padding=True,
            truncation=True,
            return_tensors="np"
        )

        outputs = session.run(
            ["sentence_embedding"],
            {
                "input_ids": inputs["input_ids"].astype(np.int64),
                "attention_mask": inputs["attention_mask"].astype(np.int64)
            }
        )

        embeddings = outputs[0].astype(np.float32)

        if normalize_embeddings:
            norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
            embeddings = embeddings / np.maximum(norms, 1e-12)

        return embeddings