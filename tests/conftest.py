import pytest
import streamlit as st


@pytest.fixture(autouse=True)
def server_address(monkeypatch):
    """AppTest has no listener. Model the local launcher unless a test overrides it."""
    original = st.get_option

    def bind(address):
        monkeypatch.setattr(st, "get_option", lambda key: address if key == "server.address" else original(key))

    bind("127.0.0.1")
    return bind
