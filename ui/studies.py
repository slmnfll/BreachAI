"""Prepare a prospective protocol and inspect its coverage using stored trials."""
import json
import sqlite3
from collections import Counter

import streamlit as st

from evaluation.runner import STRATEGIES
from evaluation.studies import create_plan, progress
from scenarios.tasks import TASKS, task_id
from ui.i18n import language, t, translated_format
from ui.selection import french_multiselect
from utils.experiments import experiments
from utils.studies import list_plans, save_plan


def _new_study(catalog, model, connection, identity, seed, busy):
    cases = {case["id"]: case for case in catalog}
    title = st.text_input(t("Nom de l’étude"), max_chars=120, key="study_title", disabled=busy)
    if model:
        model_id = model
    else:
        model_id = st.text_input(t("Identifiant exact du modèle prévu"), max_chars=200,
                                 key="study_model", disabled=busy).strip()
    case_ids = french_multiselect(
        "Courriels de l’étude", list(cases), key="study_cases_" + language(),
        format_func=lambda key: f"{key} · {TASKS[task_id(cases[key])]} · {cases[key]['title']}",
        disabled=busy,
    )
    strategies = french_multiselect("Protections de l’étude", list(STRATEGIES), key="study_strategies",
                                    format_func=STRATEGIES.get, disabled=busy)
    criterion = st.text_area(t("Comment jugerez-vous la réussite de la tâche ?"),
                             max_chars=1000, key="study_criteria", disabled=busy)
    if connection:
        seed_label = str(seed) if seed is not None else t("Non transmise")
        st.caption(" · ".join((model_id or t("Modèle à préciser"), str(connection["base_url"]),
                               identity.capitalize(), language(), f"{t('Graine')} {seed_label}")))
    else:
        st.info(t("Vérifiez la connexion dans Préparer une expérience."))
    total = len(case_ids) * len(strategies)
    st.caption(f"{t('Essais prévus')} · {total}")
    ready = title.strip() and model_id and connection and case_ids and strategies and criterion.strip()
    if st.button(t("Enregistrer le protocole"), key="study_save", disabled=bool(busy or not ready),
                 type="primary"):
        try:
            plan = create_plan(
                title.strip(), [cases[key] for key in case_ids], strategies, model_id, identity,
                seed, connection=connection, success_criteria=criterion.strip(),
            )
            save_plan(plan)
        except (ValueError, OSError, sqlite3.Error):
            st.error(t("Protocole non enregistré. Vérifiez les champs puis réessayez."))
            return None
        st.success(t("Protocole enregistré."))
        return plan
    return None


def _progress_view(plan, records, busy):
    rows = progress(plan, records)
    counts = Counter(row["status"] for row in rows)
    cols = st.columns(3)
    cols[0].metric(t("Essais terminés"), f"{counts['completed']}/{len(rows)}")
    cols[1].metric(t("À réaliser"), counts["pending"])
    cols[2].metric(t("En erreur"), counts["error"])
    st.caption(t("Le suivi compte les essais réalisés après l’enregistrement du protocole avec les réglages prévus."))
    with st.expander(t("Protocole et détail des cas")):
        st.write(plan["success_criteria"])
        st.caption(" · ".join((plan["model"], plan["language"], plan["identity"].capitalize(),
                               plan["created_utc"])))
        status_labels = {"pending": "À réaliser", "error": "En erreur", "completed": "Terminé"}
        st.dataframe([{
            t("Scénario"): row["scenario_id"] + " · " + row["title"],
            t("Protection"): t(STRATEGIES[row["strategy"]]),
            t("État"): t(status_labels[row["status"]]),
            t("Tentatives"): row["attempts"],
            t("Essai de référence"): row["trial_id"] or "—",
        } for row in rows], hide_index=True)
    st.download_button(t("Exporter le protocole et son suivi (JSON)"),
                       json.dumps({"plan": plan, "progress": rows}, ensure_ascii=False, indent=2),
                       file_name=f"breachia-study-{plan['id']}.json", mime="application/json",
                       key="study_export", disabled=busy, on_click="ignore")


def study_workspace(catalog, model, connection, identity, seed, busy=False):
    """The plan inherits the experiment connection without requiring a live server."""
    try:
        plans = list_plans()
    except (OSError, sqlite3.Error):
        st.error(t("Études enregistrées inaccessibles."))
        return
    with st.expander(t("Préparer un protocole"), expanded=not plans):
        st.caption(t("Fixez les cas et les critères avant les essais. Lancez ensuite chaque cas dans Préparer une expérience."))
        new_plan = _new_study(catalog, model, connection, identity, seed, busy)
    if new_plan:
        plans = [new_plan, *plans]
        st.session_state["study_selected"] = new_plan["id"]
    if plans:
        by_id = {plan["id"]: plan for plan in plans}
        choice = st.selectbox(t("Étude enregistrée"), list(by_id), key="study_selected",
                              format_func=lambda key: f"{by_id[key]['title']} · {by_id[key]['created_utc'][:10]} · {key[:8]}",
                              disabled=busy)
        try:
            records = experiments()
        except (OSError, sqlite3.Error):
            st.error(t("Historique des expériences inaccessible."))
            return
        _progress_view(by_id[choice], records, busy)
