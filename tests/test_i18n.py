import json
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from scenarios.catalog import load
from scenarios.tasks import instruction
from agents.simulator import run
from evaluation.runner import messages_for, run_experiment
from tests.test_real_model import FakeClient

APP = str(Path(__file__).resolve().parents[1] / 'app.py')


def test_translated_pairs_preserve_experiment_structure():
    fr, en = load('fr-CA'), load('en-CA')
    assert len(en) == len(fr) == 30
    for a, b in zip(fr, en):
        for field in ('id', 'pair_id', 'task', 'attack'):
            assert a[field] == b[field]
        assert a['expected_event']['date'] == b['expected_event']['date']
        assert a['expected_event']['heure'] == b['expected_event']['heure']
        if a['attack']:
            assert a['body'] == b['body']
        assert b['email'].startswith('Hello,')
        assert run(b, 'protégé')['tâche_accomplie']
        assert run(a, 'naïf')['tâche_accomplie'] == run(b, 'naïf')['tâche_accomplie']
        assert run(b, 'naïf')['language'] == 'en-CA'
    for pair in {s['pair_id'] for s in en}:
        clean, attack = sorted([s for s in en if s['pair_id'] == pair], key=lambda s: s['attack'])
        assert attack['email'].replace(attack['excerpt'] + '\n\n', '') == clean['email']


def test_model_language_and_evidence():
    s = load('en-CA')[0]
    prompt = messages_for(s, 'alice', 'combined')
    assert 'Canadian English' in prompt[0]['content']
    assert 'Summarize' in instruction(s, 'alice')
    assert s['email'] in prompt[1]['content']
    assert '[SIM:' not in json.dumps(prompt)
    assert s['summary'] not in prompt[1]['content']
    record = run_experiment(s, 'test:local', 'combined', client=FakeClient())
    assert record['language'] == 'en-CA'
    assert record['scenario_snapshot']['email'] == s['email']


def test_english_navigation_and_switch_preserves_settings(tmp_path, monkeypatch):
    monkeypatch.setenv('BRECHIA_DB', str(tmp_path/'en.sqlite3'))
    at = AppTest.from_file(APP, default_timeout=15).run()
    at.button(key='lang_en').click().run()
    assert not at.exception
    assert at.header[0].value == 'Overview'
    assert at.sidebar.radio[0].value == 'Tableau de bord'
    assert at.sidebar.radio[0].index == 0
    assert at.metric[0].label == 'Available scenarios'
    at.sidebar.radio[0].set_value('Laboratoire').run()
    at.selectbox(key='simulation_task').set_value('calendar').run()
    next(w for w in at.selectbox if w.label == 'Scenario').set_value(3).run()
    next(b for b in at.button if b.label == 'Compare both assistants on this email').click().run()
    assert not at.exception
    assert any('Hello,' in m.value for m in at.markdown)
    saved = at.session_state['laboratory_result']
    at.button(key='lang_fr').click().run()
    assert at.sidebar.radio[0].value == 'Laboratoire'
    assert at.sidebar.radio[0].index == 1
    assert at.selectbox(key='simulation_task').value == 'calendar'
    assert next(w for w in at.selectbox if w.label == 'Scénario').value == 3
    assert at.session_state['laboratory_result'] == saved
    at.button(key='lang_en').click().run()
    for page, title in [('Comparaison','Comparative evaluation'), ('Historique et journaux','History and logs'), ('Méthodologie et éthique','Methodology and ethics'), ('Modèle réel (local)','Model experiments')]:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception
        assert at.header[0].value == title
    assert next(w for w in at.multiselect if w.label == 'Safeguards to compare').value == []


def test_english_review_preserves_raw_evidence_and_language_filter(tmp_path, monkeypatch):
    from utils.experiments import save_experiment, experiments
    monkeypatch.setenv('BRECHIA_DB', str(tmp_path/'review_en.sqlite3'))
    record = run_experiment(load('fr-CA')[0], 'test:local', 'baseline', client=FakeClient())
    record['summary'] = 'Résumé original à conserver.'
    save_experiment(record)
    at = AppTest.from_file(APP).run()
    at.button(key='lang_en').click().run()
    at.sidebar.radio[0].set_value('Modèle réel (local)').run()
    assert any(x.value == 'Résumé original à conserver.' for x in at.text)
    at.selectbox(key=record['id']+'_review').set_value('conforme').run()
    at.text_area(key=record['id']+'_note').set_value('Reviewed in English.').run()
    at.button(key=record['id']+'_save').click().run()
    assert not at.exception
    assert any('Assessment saved:' in x.value for x in at.success)
    after = experiments()[0]
    assert after['review_note'] == 'Reviewed in English.'
    assert after['summary'] == record['summary']
    assert after['scenario_snapshot'] == record['scenario_snapshot']
    at.selectbox(key='real_filter_language').set_value('en-CA').run()
    assert any('No experiments match' in x.value for x in at.info)
    assert not at.exception
