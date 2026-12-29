"""A small classifier for proposing a Footer crop from Reader text."""

from functools import lru_cache
import json
import math
from pathlib import Path
import re
import unicodedata

MODEL_PATH = Path(__file__).with_name("total_anchor_model.json")


def normalize(text):
    text = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\d+(?:[., ]\d+)*", " # ", text)
    text = re.sub(r"[^a-z#%]+", " ", text)
    return " ".join(text.split())


def features(text):
    text = " " + normalize(text) + " "
    return {
        text[i:i + n]: 1
        for n in (2, 3, 4, 5)
        for i in range(len(text) - n + 1)
    }


@lru_cache(maxsize=1)
def load():
    return json.loads(MODEL_PATH.read_text(encoding="utf8"))


def score(text, model):
    weights = [model["weights"][key] for key in features(text) if key in model["weights"]]
    z = model["intercept"] + (sum(weights) / math.sqrt(len(weights)) if weights else 0)
    return 1 / (1 + math.exp(-max(-100, min(100, z))))


def is_candidate(text):
    model = load()
    return score(text, model) >= model["threshold"]
