import json
from pathlib import Path

def load(locale="fr-CA"):
    if locale not in ("fr-CA", "en-CA"):
        raise ValueError("Unsupported locale")
    filename = "paired.en-CA.json" if locale == "en-CA" else "paired.json"
    cases = json.loads(Path(__file__).with_name(filename).read_text(encoding="utf-8"))
    for case in cases:
        case["language"] = locale
    return cases

def load_legacy():
    """Corpus initial conservé pour la reproductibilité des anciens essais."""
    return json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf-8"))
