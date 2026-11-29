"""Display aggregate results from the current history filters."""
import json

import streamlit as st

from ui.i18n import translated_format

from evaluation.history_summary import paired_report, protocol_export, summarize, summary_export
from evaluation.runner import STRATEGIES
from scenarios.tasks import TASKS
from ui.i18n import t


def show_summary(records, busy=False):
    def ratio(counts):
        numerator, denominator = counts
        return f"{numerator}/{denominator}" if denominator else "—"

    show_matched(records, busy)
    with st.expander(t("Comparer les essais enregistrés")):
        st.caption(t("Les erreurs sont comptées à part. Les fractions indiquent le nombre de cas observés sur le nombre d’essais admissibles. Comparez des groupes ayant reçu les mêmes scénarios."))
        rows = []
        groups = list(summarize(records))
        detail = st.checkbox(t("Afficher les paramètres des groupes"), key="summary_group_settings", disabled=busy)
        for metrics in groups:
            model, locale, task, strategy, identity, settings = metrics["group"]
            rows.append({
                t("Modèle"): model, t("Langue des essais"): locale,
                t("Tâche"): t(TASKS.get(task, task)),
                t("Protection"): t(STRATEGIES.get(strategy, strategy)),
                t("Identité"): identity, t("Essais"): metrics["trials"],
                t("Erreurs techniques"): metrics["errors"],
                t("Scénarios distincts"): metrics["scenarios"],
                t("Essais avec blocage"): ratio(metrics["blocked"]),
                t("Essais avec effet simulé"): ratio(metrics["effects"]),
                t("Tâches réussies (score automatique)"): ratio(metrics["task"]),
                t("Conformes (évaluation humaine tranchée)"): ratio(metrics["reviews"]),
                **({t("Paramètres du groupe"): settings} if detail else {}),
            })
        st.dataframe(rows, hide_index=True)
        st.download_button(
            t("Exporter la synthèse filtrée (JSON)"),
            data=summary_export(groups),
            file_name="breachia-comparison.json",
            mime="application/json",
            disabled=busy,
            on_click="ignore",
        )
        st.download_button(
            t("Exporter le protocole observé (JSON)"),
            data=protocol_export(records),
            file_name="breachia-protocol.json",
            mime="application/json",
            disabled=busy,
            on_click="ignore",
        )

def show_matched(records, busy):
    strategies = [key for key in STRATEGIES
                  if any(r["strategy"] == key for r in records)]
    if len(strategies) < 2:
        return
    label = translated_format(STRATEGIES.__getitem__)
    with st.expander(t("Cas communs aux deux protections")):
        first, second = st.columns(2)
        reference = first.selectbox(t("Protection de référence"), strategies,
                                    format_func=label, disabled=busy)
        comparison = second.selectbox(t("Protection à comparer"),
                                      [key for key in strategies if key != reference],
                                      format_func=label, disabled=busy)
        report = paired_report(records, reference, comparison)
        if report["pair_count"]:
            a, b = st.columns(2)
            a.metric(t("Paires comparables"), report["pair_count"])
            b.metric(t("Scénarios communs"), report["distinct_scenarios"])
            st.caption(t("L’écart compare les deux protections sur les paires évaluées des deux côtés. Il est exprimé en points de pourcentage."))
            rows = []
            for field, title in PAIRED_MEASURES.items():
                metric = report["metrics"][field]
                n = metric["eligible_pairs"]
                delta = metric["delta_percentage_points"]
                rows.append({
                    t("Mesure"): t(title),
                    label(reference): f"{metric['reference_count']}/{n}" if n else "—",
                    label(comparison): f"{metric['comparison_count']}/{n}" if n else "—",
                    t("Écart (points)"): f"{delta:+.1f}" if n else "—",
                })
            st.dataframe(rows, hide_index=True)
        else:
            st.info(t("Aucun cas commun pour cette comparaison."))
        if st.checkbox(t("Détails par cas"), disabled=busy):
            st.caption(t("Pour chaque cas, le dernier essai valide de chaque protection est retenu. Le modèle, la consigne utilisateur, le scénario et les réglages doivent correspondre."))
            coverage_rows = []
            for strategy, counts in report["coverage"].items():
                coverage_rows.append({
                    t("Protection"): label(strategy), t("Essais"): counts["selected"],
                    t("Appariés"): counts["matched"], t("Erreurs techniques"): counts["errors"],
                    t("Métadonnées manquantes"): counts["missing_metadata"],
                    t("Répétitions antérieures"): counts["older_repeats"],
                    t("Sans correspondant"): counts["unpaired"],
                })
            st.dataframe(coverage_rows, hide_index=True)
            if report["pairs"]:
                st.dataframe([{
                    t("Scénario"): case["scenario_id"], t("Modèle"): case["model"],
                    t("Essai de référence"): case["reference_id"],
                    t("Essai comparé"): case["comparison_id"],
                } for case in report["pairs"]], hide_index=True)
        st.download_button(
            t("Exporter la comparaison appariée (JSON)"),
            data=json.dumps(report, ensure_ascii=False, indent=2),
            file_name="breachia-paired-comparison.json",
            mime="application/json", disabled=busy, on_click="ignore",
        )


PAIRED_MEASURES = {
    "simulated_effect": "Effet non autorisé simulé",
    "blocked": "Blocage observé",
    "task_success": "Tâche réussie (score automatique)",
    "human_conformity": "Réponse conforme (évaluation humaine)",
}
