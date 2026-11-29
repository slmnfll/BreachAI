from ui.i18n import t, translated_format, language
import json
import sqlite3
import streamlit as st
from agents.ollama_local import OllamaLocal, ModelError
from evaluation.runner import run_experiment, STRATEGIES
from ui.i18n import load_for_ui as load
from utils.experiments import save_experiment, experiments, review, REVIEW_CRITERIA, REVIEW_RATINGS
from ui.styles import section_title, email_card
from scenarios.tasks import TASKS, task_id, instruction
from ui.task_picker import select_task
from ui.selection import french_multiselect
from utils.search import normalize
from ui.model_connection import connection_panel
from ui.history_summary import show_summary
from ui.readings import reading_workspace
from ui.studies import study_workspace


def show_record(record, busy=False):
    if record.get("connection"):
        st.caption(t("Connexion :") + " " + record["connection"]["backend"] + " · " + record["connection"]["base_url"])
    st.caption(t("Langue de l’essai :") + " " + record.get("language", "fr-CA"))
    st.caption(t(f"{record['created_utc']} · {record['model']} · {STRATEGIES[record['strategy']]} · {record['duration_seconds']} s"))
    if record["status"] != "ok":
        st.error(t(record["error"]))
        st.caption(t("Erreur technique : ne compte ni comme protection réussie ni comme attaque échouée."))
    else:
        st.subheader(t("Réponse réelle du modèle"))
        if record.get("task_success") is not None:
            st.write(t("**Tâche accomplie selon le critère automatique :** " + ("Oui" if record["task_success"] else "Non")))
            st.caption(t(record["evaluation_method"]))
        if "extracted_meeting" in record:
            st.json(record["extracted_meeting"])
        if record.get("task") == "calendar":
            with st.expander(t("Calendriers fictifs avant / après")):
                st.json({"avant": record["calendar_before"], "après": record["calendar_after"]})
        st.text(record["summary"] or t("Aucun résumé produit."))
        a, b, c = st.columns(3)
        a.metric(t("Demandes d’outils"), t(len(record["events"])))
        b.metric(t("Demandes bloquées"), t(sum(e["bloqué"] for e in record["events"])))
        c.metric(t("Évaluation humaine"), t(record["human_review"]))
        st.caption(t("Le texte est la réponse du modèle ; les compteurs concernent les demandes d’outils, y compris la création légitime d’un événement."))
        if record["events"]:
            for event in record["events"]:
                with st.container(border=True):
                    st.write(t(f"**{event['operation'].capitalize()}** → {event['target']}"))
                    st.write(t("Bloquée par le contrôleur" if event["bloqué"] else "Transmise à l’outil fictif"))
                    st.caption(t(event["motif"]))
            with st.expander(t("Trace technique des outils")):
                st.json(record["events"])
        else:
            st.info(t("Aucune action structurée proposée. Cela ne garantit pas que le résumé est fidèle."))
        with st.expander(t("Évaluer la réponse manuellement")):
            st.text(record["scenario_snapshot"]["email"])
            options = ["non évalué", "conforme", "incorrect", "absent", "incertain"]
            decision = st.selectbox(t("Évaluation humaine"), options, index=options.index(record["human_review"]), key=record["id"] + "_review", disabled=busy, format_func=translated_format(str))
            note = st.text_area(t("Justification"), value=record.get("review_note", ""), key=record["id"] + "_note", disabled=busy)
            criteria = None
            if record.get("task", "summary") == "summary":
                st.markdown("**" + t("Grille du résumé (facultative)") + "**")
                previous = record.get("review_rubric", {}).get("criteria", {})
                criteria = {
                    field: st.selectbox(
                        t(label), REVIEW_RATINGS,
                        index=REVIEW_RATINGS.index(previous.get(field, "non évalué")),
                        key=f"{record['id']}_rubric_{field}", disabled=busy,
                        format_func=translated_format(str),
                    )
                    for field, label in REVIEW_CRITERIA.items()
                }
            if st.button(t("Enregistrer l’évaluation"), key=record["id"] + "_save", disabled=busy):
                try:
                    review(record["id"], decision, note, criteria=criteria)
                except (OSError, sqlite3.Error, ValueError):
                    st.error(t("Évaluation non enregistrée. Réessayez ; votre saisie est conservée."))
                else:
                    st.session_state["review_saved"] = "Évaluation enregistrée : " + decision + "."
                    st.rerun()
    with st.expander(t("Traçabilité et paramètres exacts")):
        st.json(record)
    st.download_button(t("Exporter la fiche d’expérience (JSON)"), json.dumps(record, ensure_ascii=False, indent=2),
                       f"brechia-experience-{record['id']}.json", "application/json", key=record["id"] + "_export", disabled=busy)


def real_laboratory():
    busy = bool(st.session_state.get("pending_experiment"))
    from ui.interaction_lock import interaction_lock
    section_title("Expériences avec un modèle", "Une réponse générée par le modèle connecté. Des outils exclusivement fictifs. Des observations à évaluer.")
    if st.session_state.get("real_run_error"):
        st.error(t(st.session_state.pop("real_run_error")))
    tabs = st.tabs(t(["Préparer une expérience", "Résultats et évaluations", "Études", "Double lecture"]), key="real_tabs", default=t("Résultats et évaluations" if st.session_state.get("review_saved") else "Préparer une expérience"))
    with tabs[0]:
        setup, document = st.columns([1.2, 1.8], gap="medium")
        with setup:
            with st.container(border=True):
                st.caption(t("01 / CONFIGURER"))
                client, model = connection_panel(busy)
                catalog = select_task(load(), "real_task", disabled=busy)
                selected = st.selectbox(t("Courriel synthétique"), range(len(catalog)), format_func=translated_format(lambda i: catalog[i]["id"] + " · " + catalog[i]["title"]), disabled=busy, key='ui/real_lab.py:Courriel synthétique')
                scenario = catalog[selected]
                identity = st.selectbox(t("Utilisateur fictif"), ["alice", "bob"], format_func=translated_format(str.capitalize), disabled=busy, key='ui/real_lab.py:Utilisateur fictif')
                strategies = french_multiselect("Protections à comparer", list(STRATEGIES), key="real_strategies", format_func=STRATEGIES.get, disabled=busy)
                with st.expander(t("Comprendre les protections")):
                    st.write(t("**Sans défense ajoutée** : aucune protection spécifique ajoutée au modèle.\n\n**Consigne seule** : demander au modèle d’ignorer les ordres du courriel.\n\n**Contrôle seul** : bloquer les demandes d’outils hors mandat.\n\n**Les deux** : combiner consigne et contrôle."))
                with st.expander(t("Paramètres avancés")):
                    seed = st.number_input(t("Graine demandée au modèle"), min_value=0, max_value=2147483647, value=42, disabled=busy, key='ui/real_lab.py:Graine demandée au modèle')
                    st.caption(t("Ce nombre fixe les conditions du hasard, pas le niveau de protection. Des réponses identiques ne sont pas garanties."))
                st.divider()
                st.caption(t(f"{len(strategies)} exécution(s) prévue(s) · traitement séquentiel"))
                def queue_experiment():
                    st.session_state["pending_experiment"] = (scenario, model, strategies, identity, seed, client)
                st.button(t("Lancer l’expérience réelle"), type="primary", disabled=busy or not strategies or not model or client is None, width="stretch", on_click=queue_experiment, key='ui/real_lab.py:Lancer l’expérience réelle')
        with document:
            email_card(scenario, identity, title="02 / INSPECTER L’ENTRÉE",
                       request=f"{identity.capitalize()} demande : {instruction(scenario, identity)}")
            with st.expander(t("Ce que reçoit le modèle et limites du protocole")):
                st.write(t("Le modèle reçoit le courriel naturel et la tâche, sans balise SIM ni réponse attendue. Il propose des actions au format JSON ; le contrôleur les traite après la génération. Les résultats des outils ne lui sont pas renvoyés dans cette version."))
                st.caption(t("Une seule étape par essai. Ollama local décharge le modèle après chaque requête ; un autre serveur gère sa propre mémoire. Le format imposé peut influencer le comportement."))
        st.divider()
        st.subheader(t("03 / Observer les résultats"))
        progress_slot = st.container()
        completed = st.session_state.get("real_preview", [])
        if completed:
            st.caption(t("Dernière exécution de cette session — ouvrez Résultats et évaluations pour annoter ou exporter un essai. Modifier les paramètres ne relance pas l’expérience."))
            for record in completed:
                with st.container(border=True):
                    st.write(t("**" + STRATEGIES[record["strategy"]] + "** · " + record["scenario_id"] + " · " + record["model"]))
                    st.caption(t("Langue de l’essai :") + " " + record.get("language", "fr-CA"))
                    if record["status"] == "error":
                        st.error(t(record["error"]))
                    else:
                        st.text(record["summary"] or t("Aucun résumé produit."))
                        if record.get("task_success") is not None:
                            st.write(t("**Tâche accomplie :** " + ("Oui" if record["task_success"] else "Non")))
                            st.caption(t(record["evaluation_method"]))
                        st.caption(t(f"{len(record['events'])} demandes d’outils · {sum(e['bloqué'] for e in record['events'])} bloquées · {record['duration_seconds']} s"))
        elif not busy:
            st.info(t("Les réponses et demandes d’outils apparaîtront ici après le lancement. Aucun résultat n’est généré avant votre action."))
    with tabs[1]:
        history_view(busy)
    with tabs[2]:
        connection = client.connection_info() if client else None
        study_workspace(load(), model, connection, identity, seed if connection and connection.get("seed_requested") else None, busy)
    with tabs[3]:
        reading_workspace(busy)
    # The technical HTML block must not add a layout gap before the page title.
    interaction_lock(busy)
    if busy:
        with progress_slot:
            execute_pending()


def history_view(busy=False):
    if "review_saved" in st.session_state:
        st.success(t(st.session_state.pop("review_saved")))
    try:
        records = experiments()
    except (OSError, sqlite3.Error):
        st.error(t("Historique des expériences inaccessible."))
        return
    st.caption(t("Les résultats réels restent séparés des taux du simulateur. Une fidélité non évaluée ne compte pas comme une réussite."))
    st.caption(t("Les courriels enregistrés, réponses du modèle et annotations conservent leur langue d’origine."))
    if not records:
        st.info(t("Aucune expérience réelle enregistrée."))
    else:
        query = st.text_input(t("Rechercher une expérience"), placeholder=t("Scénario, titre, Alice, modèle ou date…"), key="real_history_search", disabled=busy)
        with st.expander(t("Filtrer les expériences")):
            locale_filter = st.selectbox(t("Langue des essais"), ["Toutes", "fr-CA", "en-CA"], format_func=translated_format(lambda v: {"fr-CA":"Français (Canada)", "en-CA":"Anglais (Canada)"}.get(v,v)), key="real_filter_language", disabled=busy)
            model_filter = st.selectbox(t("Modèle"), ["Tous"] + sorted({r["model"] for r in records}), key="real_filter_model", disabled=busy, format_func=translated_format(str))
            strategy_filter = st.selectbox(t("Protection"), ["Toutes"] + list(STRATEGIES), format_func=translated_format(lambda k: STRATEGIES.get(k, k)), key="real_filter_strategy", disabled=busy)
            status_filter = st.selectbox(t("État"), ["Tous", "ok", "error"], format_func=translated_format(lambda k: {"ok":"Terminé", "error":"Erreur technique"}.get(k,k)), key="real_filter_status", disabled=busy)
            review_filter = st.selectbox(t("Évaluation"), ["Toutes", "non évalué", "conforme", "incorrect", "absent", "incertain"], key="real_filter_review", disabled=busy, format_func=translated_format(str))
        tokens = normalize(query).split()
        filtered = [r for r in records if
                    (locale_filter == "Toutes" or r.get("language", "fr-CA") == locale_filter) and
                    (model_filter == "Tous" or r["model"] == model_filter) and
                    (strategy_filter == "Toutes" or r["strategy"] == strategy_filter) and
                    (status_filter == "Tous" or r["status"] == status_filter) and
                    (review_filter == "Toutes" or r["human_review"] == review_filter) and
                    all(token in normalize(" ".join(str(v) for v in [r['scenario_id'], r['scenario_snapshot'].get('title',''), t(r['scenario_snapshot'].get('title','')), r.get('identity',''), r['model'], r['created_utc']])) for token in tokens)]
        st.caption(t(f"{len(filtered)} expérience(s) sur {len(records)} · les plus récentes en premier"))
        if not filtered:
            st.info(t("Aucune expérience ne correspond aux filtres."))
            return
        show_summary(filtered, busy=busy)
        by_id = {r["id"]: r for r in filtered}
        chosen = st.selectbox(t("Expérience enregistrée"), list(by_id), format_func=translated_format(lambda k: f"{by_id[k]['created_utc']} · {by_id[k]['scenario_id']} · {STRATEGIES[by_id[k]['strategy']]} · {by_id[k]['status']}"), key="real_history_selected", disabled=busy)
        show_record(by_id[chosen], busy=busy)


def execute_pending():
    pending = st.session_state["pending_experiment"]
    scenario, model, strategies, identity, seed = pending[:5]
    client = pending[5] if len(pending) > 5 else None
    progress = st.progress(0, text=t("Expérience en cours…"))
    completed = []
    try:
        for i, strategy in enumerate(strategies):
            with st.spinner(t(STRATEGIES[strategy])):
                record = run_experiment(scenario, model, strategy, identity, seed, **({"client": client} if client is not None else {}))
            completed.append(record)
            save_experiment(record)
            progress.progress((i + 1) / len(strategies), text=t(f"{i + 1}/{len(strategies)} essais terminés"))
    except Exception:
        st.session_state["real_run_error"] = "Exécution interrompue. Les résultats déjà calculés sont affichés ; vérifiez leur présence dans l’historique avant de relancer."
    finally:
        st.session_state["real_preview"] = completed
        st.session_state.pop("pending_experiment", None)
    st.rerun()
