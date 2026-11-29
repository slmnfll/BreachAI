"""Connection controls; credentials remain in session memory, never in experiment records."""
import hashlib
import streamlit as st
from agents.ollama_local import OllamaLocal, ModelError
from agents.openai_compatible import OpenAICompatible
from ui.i18n import t, translated_format


def connection_panel(busy):
    backend = st.selectbox(t('Connexion au modèle'), ['ollama', 'compatible'],
                           format_func=translated_format(lambda k: {'ollama':'Ollama sur ce Mac', 'compatible':'Serveur compatible Chat Completions'}[k]),
                           key='model_backend', disabled=busy)
    base_url, api_key, mode, seed = '', '', 'json_schema', True
    error = None
    if backend == 'compatible':
        st.caption(t('Connectez un serveur déjà disponible. Aucun modèle n’est installé ou téléchargé par BrècheIA.'))
        base_url = st.text_input(t('Adresse de base du serveur'), value='http://127.0.0.1:1234/v1', key='compatible_url', disabled=busy)
        api_key = st.text_input(t('Clé d’accès (facultative)'), type='password', key='compatible_key', disabled=busy)
        st.caption(t('La clé reste dans cette session et n’est pas enregistrée dans les journaux. Un serveur distant reçoit le courriel synthétique ; utilisez un serveur que vous êtes autorisé à solliciter.'))
        with st.expander(t('Options de compatibilité')):
            mode = st.selectbox(t('Format demandé au serveur'), ['json_schema', 'json_object'], key='compatible_format', disabled=busy,
                                format_func=translated_format(lambda k: {'json_schema':'Schéma JSON', 'json_object':'Objet JSON avec schéma dans la consigne'}[k]))
            seed = st.checkbox(t('Envoyer la graine au serveur'), value=True, key='compatible_seed', disabled=busy)
            st.caption(t('Si le serveur refuse ces paramètres, ajustez-les puis relancez. Aucun changement automatique du protocole n’est effectué.'))
        try:
            client = OpenAICompatible(base_url, api_key, mode, seed)
        except ModelError as exc:
            client, error = None, str(exc)
    else:
        client = OllamaLocal()
    signature = hashlib.sha256(repr((backend, base_url, api_key, mode, seed)).encode()).hexdigest()
    previous = st.session_state.get('model_connection_signature')
    if previous is not None and previous != signature:
        st.session_state['local_models'] = []
        st.session_state.pop('model_detection_error', None)
    st.session_state['model_connection_signature'] = signature
    if error:
        st.warning(t(error))
    label = 'Détecter les modèles locaux' if backend == 'ollama' else 'Détecter les modèles du serveur'
    if st.button(t(label), width='stretch', disabled=busy or client is None, key='detect_models'):
        try:
            st.session_state['local_models'] = [m['name'] for m in client.models()]
            st.session_state.pop('model_detection_error', None)
        except ModelError as exc:
            st.session_state['local_models'] = []
            st.session_state['model_detection_error'] = str(exc)
    if st.session_state.get('model_detection_error'):
        st.warning(t(st.session_state['model_detection_error']))
    models = st.session_state.get('local_models', [])
    model = st.selectbox(t('Modèle disponible'), models, key='selected_server_model', disabled=busy) if models else None
    if not models:
        st.caption(t('Aucun modèle détecté. Vérifiez que le serveur fonctionne, puis lancez la détection.'))
    return client, model
