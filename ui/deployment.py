"""Only a server explicitly bound to loopback exposes the personal laboratory."""
import streamlit as st


def public_demo():
    return st.get_option("server.address") not in ("127.0.0.1", "::1", "localhost")
