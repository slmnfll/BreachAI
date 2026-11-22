from ui.i18n import t, translated_format, language
import streamlit as st
from scenarios.tasks import TASKS, task_id

def select_task(catalog, key, disabled=False):
    task = st.selectbox(t("Tâche à évaluer"), list(TASKS), format_func=translated_format(TASKS.get), key=key, disabled=disabled)
    return [s for s in catalog if task_id(s) == task]
