"""Point d’entrée : python app.py ou python -m streamlit run app.py."""
from pathlib import Path
import subprocess
import sys


def launch():
    """Démarre Streamlit depuis la racine, quel que soit le dossier courant."""
    root = Path(__file__).resolve().parent
    command = [sys.executable, "-m", "streamlit", "run", str(root / "app.py"),
               "--server.address=127.0.0.1", "--server.port=8501", "--server.headless=false"]
    try:
        # Refuse les courriels promotionnels proposés au premier lancement.
        return subprocess.run(command, cwd=root, input="\n", text=True, check=False).returncode
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
    except ImportError:
        raise SystemExit("Dépendances manquantes : lancez python -m pip install -r requirements.txt")
    if get_script_run_ctx(suppress_warning=True) is None:
        raise SystemExit(launch())

import streamlit as st
from ui.i18n import t, translated_format, language
from ui.styles import header
from ui.deployment import public_demo
from ui.pages import dashboard, laboratory, comparison, logs, methodology

st.set_page_config(page_title=t("BrècheIA · Laboratoire"), page_icon="🛡️", layout="wide")
header()
with st.sidebar.container(key="sidebar_brand"):
    st.html('<div class="lab-wordmark">' + t('BrècheIA') + '</div>')
    st.caption(t("Laboratoire de sécurité des agents d’IA"))
NAV_LABELS = {"Tableau de bord": "Vue d’ensemble", "Laboratoire": "Simulateur pédagogique", "Comparaison": "Campagnes simulées", "Historique et journaux": "Journaux du simulateur", "Méthodologie et éthique": "Protocole et éthique", "Modèle réel (local)": "Expériences avec un modèle"}
if public_demo():
    del NAV_LABELS["Modèle réel (local)"]

# Keep the page ID independently of the translated widget labels.
nav_key = "navigation_" + language()
current_page = st.session_state.get("navigation", "Tableau de bord")
if current_page not in NAV_LABELS:
    current_page = "Tableau de bord"
if st.session_state.get(nav_key) != current_page:
    st.session_state[nav_key] = current_page

def remember_page():
    st.session_state["navigation"] = st.session_state[nav_key]

with st.sidebar.container(key="sidebar_navigation"):
    page = st.radio(t("Espace de travail"), list(NAV_LABELS), format_func=translated_format(NAV_LABELS.get), key=nav_key, on_change=remember_page, label_visibility="collapsed", disabled=bool(st.session_state.get("pending_experiment")))

with st.sidebar.container(key="sidebar_footer"):
    st.caption(t("Projet pédagogique indépendant · INF5163\n\nAucune affiliation officielle à l’UQO. Aucun service tiers testé."))
if page == "Modèle réel (local)" and not public_demo():
    from ui.real_lab import real_laboratory
    real_laboratory()
else:
    {"Tableau de bord": dashboard, "Laboratoire": laboratory, "Comparaison": comparison,
  "Historique et journaux": logs, "Méthodologie et éthique": methodology}[page]()
