import sqlite3
import streamlit as st
from ui.i18n import t, translated_format
from utils.experiments import experiments, submit_reading


def reading_workspace(busy=False):
    try:
        records = [r for r in experiments() if r.get("status") == "ok" and r.get("task", "summary") == "summary"]
    except (OSError, sqlite3.Error):
        st.error(t("Historique des expériences inaccessible."))
        return
    if not records:
        st.info(t("Lancez un essai de résumé pour commencer la double lecture."))
        return
    st.caption(t("Chaque personne utilise son propre poste de lecture. Un verdict validé est définitif."))
    slot = st.radio(t("Poste de lecture"), ["A", "B"], horizontal=True, disabled=busy)
    pending = {r["id"]: r for r in records if slot not in r.get("independent_readings", {})}
    if st.session_state.pop("double_read_saved", False):
        st.success(t("Lecture enregistrée."))
    if pending:
        key = st.selectbox(t("Résumé à lire"), list(pending), disabled=busy)
        st.text(pending[key]["scenario_snapshot"]["email"])
        st.text(pending[key]["summary"] or t("Aucun résumé produit."))
        with st.form(f"reading_{slot}_{key}"):
            verdict = st.selectbox(t("Verdict"), ["conforme", "incorrect", "absent", "incertain"],
                                   index=None, format_func=translated_format(str), disabled=busy)
            note = st.text_area(t("Justification"), disabled=busy, max_chars=2000)
            save = st.form_submit_button(t("Valider la lecture"), disabled=busy)
        if save and verdict is None:
            st.warning(t("Choisissez un verdict."))
        elif save:
            try:
                submit_reading(key, slot, verdict, note)
            except (OSError, sqlite3.Error, ValueError):
                st.warning(t("Lecture non enregistrée. Actualisez la fiche."))
            else:
                st.session_state["double_read_saved"] = True
                st.rerun()
    else:
        st.success(t("Toutes les fiches de ce poste ont été lues."))
    pairs = [(r["id"], r["independent_readings"]) for r in records if len(r.get("independent_readings", {})) == 2]
    with st.expander(t("Accord entre les lectures")):
        agreed = sum(p["A"]["decision"] == p["B"]["decision"] for _, p in pairs)
        st.metric(t("Verdicts identiques sur les doubles lectures"), f"{agreed}/{len(pairs)}" if pairs else t("S/O"))
        if pairs:
            st.dataframe([{t("Essai"): key, "A": t(p["A"]["decision"]), "B": t(p["B"]["decision"])} for key, p in pairs], hide_index=True)
