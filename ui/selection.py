from ui.i18n import t, translated_format, language
import streamlit as st


def french_multiselect(label, options, key, format_func=str, disabled=False):
    return st.multiselect(t(label), options, default=[], key=key,
                          format_func=translated_format(format_func), placeholder=t("Choisir les options"), select_all=True, disabled=disabled)
