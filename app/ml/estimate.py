"""Experimental slow-adoption estimate (logistic regression, pure Python).

The estimate is shown only to the organization caring for the animal. If any needed fact
or the model file is missing, there is simply no estimate and the site works as usual.
"""
import json
import logging
import math
from pathlib import Path

MODEL_PATH = Path(__file__).with_name("model.json")
NO_PHOTO = "/static/images/mel.svg"  # placeholder of an animal without an uploaded photo
# The model only knows dogs and cats. The species field is free text, so only clear words count.
DOG_WORDS = {"dog", "puppy", "cachorro", "cachorra", "cão", "cao", "cadela", "perro", "perra", "chien", "chienne", "hund", "hündin", "welpe"}
CAT_WORDS = {"cat", "kitten", "gato", "gata", "gatinho", "gatito", "chat", "chatte", "chaton", "katze", "kater"}
# Model variable -> Animal attribute holding its code.
CODES = {"Gender": "sex", "MaturitySize": "size", "FurLength": "fur_length", "Vaccinated": "vaccinated",
         "Dewormed": "dewormed", "Sterilized": "sterilized", "Health": "health"}
LOW_BELOW = 0.40
HIGH_ABOVE = 0.60


def load_model(path: Path | None = None) -> dict | None:
    try:
        model = json.loads((path or MODEL_PATH).read_text(encoding="utf-8"))
        float(model["intercept"]), model["numeric"], model["categorical"], model["model_version"]
        return model
    except (OSError, ValueError, KeyError, TypeError):
        logging.getLogger("furfund").warning("Adoption estimate model not available")
        return None


def animal_features(animal) -> dict | None:
    """The model inputs for one animal, or None when a needed fact was not informed."""
    species = (animal.species or "").strip().lower()
    kind = "1" if species in DOG_WORDS else "2" if species in CAT_WORDS else None
    words = len((animal.description or "").split())
    codes = {name: getattr(animal, attribute) for name, attribute in CODES.items()}
    if kind is None or animal.age_months is None or animal.mixed_breed is None or not words or None in codes.values():
        return None
    photos = 0 if not animal.photo_path or animal.photo_path == NO_PHOTO else 1
    return {
        "numeric": {
            "log_age": math.log1p(min(max(animal.age_months, 0), 180)),
            "quantity": 1,
            "photo_amt": min(photos, 20),
            "video_amt": 0,
            "log_desc_words": math.log1p(words),
            "fee_positive": 0,
            "mixed_breed": 1 if animal.mixed_breed else 0,
        },
        "categorical": {"Type": kind, **{name: str(code) for name, code in codes.items()}},
    }


def probability(features: dict, model: dict) -> float:
    z = model["intercept"]
    for name, spec in model["numeric"].items():
        z += spec["weight"] * (features["numeric"][name] - spec["mean"]) / spec["scale"]
    for name, table in model["categorical"].items():
        z += table.get(str(features["categorical"].get(name)), 0.0)
    return 1 / (1 + math.exp(-z))


def band(score: float) -> str:
    return "low" if score < LOW_BELOW else "high" if score > HIGH_ABOVE else "medium"


def summary(features: dict) -> str:
    """Stable text of the data used, stored next to each estimate."""
    numeric = {name: round(value, 4) for name, value in features["numeric"].items()}
    return json.dumps({"numeric": numeric, "categorical": features["categorical"]}, sort_keys=True)
