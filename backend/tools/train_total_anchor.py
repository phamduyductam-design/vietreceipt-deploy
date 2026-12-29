"""Train a total-line proposal model and evaluate on a separate receipt split."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import normalize as normalize_features

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.total_anchor import features, score


def records(path):
    with path.open(encoding="utf8") as source:
        return [json.loads(line) for line in source if line.strip()]


def stats(gold, predicted):
    tp = int(np.sum(predicted & gold))
    fp = int(np.sum(predicted & ~gold))
    fn = int(np.sum(~predicted & gold))
    return {
        "true_positive": tp, "false_positive": fp, "false_negative": fn,
        "precision": tp / (tp + fp) if tp + fp else 0,
        "recall": tp / (tp + fn) if tp + fn else 0,
    }


def train(rows):
    vectorizer = DictVectorizer()
    x = vectorizer.fit_transform([features(row["text"]) for row in rows])
    y = [row["label"] == "total_amount" for row in rows]
    model = LogisticRegression(C=10, max_iter=1000, class_weight="balanced", random_state=32)
    model.fit(normalize_features(x), y)
    return {
        "version": "footer-total-anchor-v1",
        "intercept": float(model.intercept_[0]),
        "weights": {key: round(float(w), 8) for key, w in zip(vectorizer.feature_names_, model.coef_[0], strict=True)},
    }


def predict(rows, model):
    return np.asarray([score(row["text"], model) for row in rows])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("train", type=Path)
    parser.add_argument("validation", type=Path)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    rows, validation = records(args.train), records(args.validation)
    groups = [r["receipt_id"] for r in rows]
    validation_groups = {r["receipt_id"] for r in validation}
    if set(groups) & validation_groups:
        raise ValueError("Training and validation receipts overlap")

    split = GroupShuffleSplit(n_splits=1, test_size=.2, random_state=32)
    fit_idx, tune_idx = next(split.split(rows, groups=groups))
    calibration_model = train([rows[i] for i in fit_idx])
    tune = [rows[i] for i in tune_idx]
    gold = np.asarray([r["label"] == "total_amount" for r in tune])
    probabilities = predict(tune, calibration_model)
    choices = [(float(cut), stats(gold, probabilities >= cut)) for cut in np.arange(.50, 1, .005)]
    threshold, calibration = max(
        [(cut, m) for cut, m in choices if m["precision"] >= .97 and m["true_positive"] >= 10]
        or [(1., stats(gold, probabilities >= 1.))],
        key=lambda choice: (choice[1]["recall"], choice[1]["precision"], choice[0]),
    )
    model = train(rows)
    model["threshold"] = round(threshold, 4)
    scores = stats(
        np.asarray([r["label"] == "total_amount" for r in validation]),
        predict(validation, model) >= model["threshold"],
    )
    report = {
        "version": model["version"], "threshold": model["threshold"],
        "training_lines": len(rows), "training_receipts": len(set(groups)),
        "validation_lines": len(validation), "validation_receipts": len(validation_groups),
        "validation_labels": dict(Counter(r["label"] for r in validation)),
        "threshold_calibration": calibration, "internal_validation": scores,
        "scope": "Partner OCR line labels. Used to propose crop only, not to output values.",
    }
    args.model.write_text(json.dumps(model, separators=(",", ":")) + "\n", encoding="utf8")
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
