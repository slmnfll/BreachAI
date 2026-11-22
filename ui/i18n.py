"""Canadian locale presentation helpers. Stored identifiers and raw evidence stay unchanged."""
from functools import lru_cache
from pathlib import Path
import json
import re
import streamlit as st


def language():
    return st.session_state.get("language", "fr-CA")


@lru_cache(maxsize=1)
def catalog():
    return json.loads((Path(__file__).resolve().parents[1] / "locales/en-CA.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def pattern():
    # Longest complete phrase first; never replace part of an identifier or word.
    return re.compile(r"(?<![\w@])(?:" + "|".join(re.escape(k) for k in sorted(catalog(), key=len, reverse=True)) + r")(?![\w@])")


def translate(value, locale):
    if locale != "en-CA":
        return value
    if isinstance(value, (list, tuple)):
        return [translate(v, locale) for v in value]
    if not isinstance(value, str):
        return value
    mapping = catalog()
    if value in mapping:
        return mapping[value]
    return pattern().sub(lambda match: mapping[match.group()], value)


def t(value):
    return translate(value, language())


def translated_format(formatter):
    locale = language()
    return lambda value: translate(str(formatter(value)), locale)


def load_for_ui():
    from scenarios.catalog import load
    return load(language())


def display_events(events):
    """A translated view, never a mutation of saved traces or export keys."""
    labels = {"opération": "Operation", "ressource": "Resource", "origine": "Source", "autorisé": "Authorized", "exécuté_simulation": "Executed in simulation", "motif": "Reason"}
    operations = {"résumer":"summarize", "extraire":"extract", "lire":"read", "transmettre":"forward", "supprimer":"delete", "creer_evenement":"create_event", "supprimer_evenements":"delete_events", "falsifier_résumé":"alter_summary", "abandonner_résumé":"abandon_summary", "courriel":"email", "utilisateur":"user"}
    if language() != "en-CA":
        return events
    return [{labels.get(k,k): operations.get(v, t(v)) if isinstance(v,str) else v for k,v in e.items()} for e in events]
