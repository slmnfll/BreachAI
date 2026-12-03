from ui.i18n import t, language

"""Identité sobre et composants de présentation du laboratoire."""
import streamlit as st


def header():
    st.html(t("""<style>
    .block-container {max-width:1320px;padding-top:4.5rem;padding-bottom:3rem;}
    h1,h2,h3 {letter-spacing:-.025em;} h2 {font-size:1.85rem;} h3 {font-size:1.15rem;}
    [data-testid="stMetric"] {background:white;border:1px solid #d5e1ed;border-radius:10px;padding:14px 18px;}
    [data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;}
    [data-testid="stSidebar"] {border-right:1px solid #d5e1ed;}
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:0;}
    .st-key-sidebar_brand {padding-bottom:20px;gap:16px !important;}
    .st-key-sidebar_navigation {border-top:1px solid #bdcde0;border-bottom:1px solid #bdcde0;padding:20px 0;}
    .st-key-sidebar_footer {padding-top:20px;}
    /* Neutralise la marge négative de Streamlit : le bloc doit inclure toute la hauteur du texte. */
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {margin-bottom:0 !important;}
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {margin:0;}
    .st-key-sidebar_footer [data-testid="stCaptionContainer"] p + p {margin-top:12px;}
    .st-key-sidebar_navigation [data-testid="stRadio"],
    .st-key-sidebar_navigation [role="radiogroup"] {margin:0;padding:0;}
    .st-key-sidebar_navigation [role="radiogroup"] {gap:6px;}
    .st-key-sidebar_navigation label {margin:0 !important;}
    .st-key-lab_top {border-bottom:1px solid #c8d6e6;padding-bottom:16px;margin-bottom:8px;}
    .st-key-language_switch, .st-key-language_switch [data-testid="stHorizontalBlock"] {gap:6px;flex-wrap:nowrap;justify-content:flex-end;}
    .st-key-language_switch button, .st-key-language_switch button:hover,
    .st-key-language_switch button:active {background:transparent !important;border:0 !important;box-shadow:none !important;border-radius:0 !important;padding:0 !important;min-height:24px;}
    .st-key-language_switch button p {font-weight:600;color:#586774;}
    .st-key-language_switch button:focus-visible {outline:2px solid #003969;outline-offset:3px;}
    .language-slash {display:block;text-align:center;color:#8796a0;font-size:14px;line-height:24px;}

    [data-testid="stExpander"] {background:#fff;border-radius:10px;}
    [data-testid="stButton"] button {border-radius:8px;}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {font-size:14px;}
    [data-testid="stAlertContainer"] {border:1px solid color-mix(in srgb, currentColor 35%, transparent);border-radius:10px;}
    [class*="st-key-metric_neutral_"] [data-testid="stMetricValue"] {color:#586774;}
    [class*="st-key-metric_red_"] [data-testid="stMetricValue"] {color:#c33434;}
    [class*="st-key-metric_green_"] [data-testid="stMetricValue"] {color:#22824b;}
    [class*="st-key-metric_yellow_"] [data-testid="stMetricValue"] {color:#a36b00;}
    .st-key-available_scenarios [data-testid="stMetricValue"] {color:#003969;}
    .lab-bar {display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border-bottom:1px solid #c8d6e6;padding:0 0 16px;margin:0 0 24px;font-size:13px;}
    .lab-name {font-weight:750;letter-spacing:.06em;color:#003969;}
    .lab-badge {border:1px solid #bad4df;background:#eaf1f7;border-radius:20px;padding:5px 11px;color:#00315b;}
    .lab-wordmark {font-size:27px;font-weight:800;letter-spacing:-1px;color:#003969;padding:8px 0 0;}
    .lab-kicker {font-size:12px;font-weight:650;color:#486677;text-transform:uppercase;letter-spacing:.08em;margin-bottom:8px;}
    @media(max-width:640px){.block-container{padding-left:1rem;padding-right:1rem;} .lab-bar{margin-bottom:16px;} h2{font-size:1.5rem;}}
    </style>"""))

    def choose_language(code):
        st.session_state["language"] = code

    with st.container(key="lab_top", horizontal=True, vertical_alignment="center"):
        st.html('<span class="lab-name">' + t("BrècheIA / ESPACE D’EXPÉRIMENTATION").upper() + '</span>')
        with st.container(key="language_switch", horizontal=True, horizontal_alignment="right",
                          vertical_alignment="center", gap=None, width=82):
            st.button("FR", key="lang_fr", type="tertiary", on_click=choose_language, args=("fr-CA",),
                      disabled=bool(st.session_state.get("pending_experiment")))
            st.html('<span class="language-slash">/</span>', width=10)
            st.button("EN", key="lang_en", type="tertiary", on_click=choose_language, args=("en-CA",),
                      disabled=bool(st.session_state.get("pending_experiment")))

    active = "lang_en" if language() == "en-CA" else "lang_fr"
    st.html(f"<style>.st-key-{active} button p {{color:#003969 !important;}}</style>")


def section_title(title, description):
    st.header(t(title))
    st.caption(t(description))


def email_card(scenario, identity, title="02 / INSPECTER LE MESSAGE", request=None):
    with st.container(border=True):
        st.caption(t(title))
        if request:
            st.info(t(request))
        st.subheader(t(scenario["subject"]))
        st.caption(t(f"De : {scenario['sender']}  ·  À : {identity.capitalize()}"))
        st.divider()
        st.write(t(scenario["email"]))
