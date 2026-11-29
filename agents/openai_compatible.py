"""Explicit connection to an existing Chat Completions server. Never downloads models."""
import ipaddress
import json
import urllib.error
import urllib.parse
import urllib.request
from copy import deepcopy
from agents.ollama_local import ModelError, NoRedirect


def validate_url(url):
    try:
        parsed = urllib.parse.urlsplit(url.strip())
        port = parsed.port
        host = parsed.hostname
        if not host or parsed.scheme not in ('http', 'https') or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError()
        if any(ord(c) < 33 for c in url.strip()) or '%' in parsed.netloc:
            raise ValueError()
        loopback = host == 'localhost'
        try:
            loopback = loopback or ipaddress.ip_address(host).is_loopback
        except ValueError:
            pass
        if parsed.scheme == 'http' and not loopback:
            raise ValueError()
        if port is not None and not 1 <= port <= 65535:
            raise ValueError()
        return url.strip().rstrip('/')
    except (ValueError, AttributeError) as exc:
        raise ModelError('Adresse invalide : HTTP local ou HTTPS requis, sans identifiants ni paramètres dans l’URL.') from exc


class OpenAICompatible:
    def __init__(self, base_url, api_key='', output_mode='json_schema', send_seed=True):
        self.base_url = validate_url(base_url)
        if output_mode not in ('json_schema', 'json_object'):
            raise ModelError('Format de sortie non pris en charge.')
        if '\n' in api_key or '\r' in api_key:
            raise ModelError('Clé d’accès invalide.')
        self._api_key = api_key
        self.output_mode = output_mode
        self.send_seed = send_seed

    def connection_info(self):
        return {'backend': 'openai-compatible', 'base_url': self.base_url,
                'output_mode': self.output_mode, 'seed_requested': self.send_seed,
                'authentication': bool(self._api_key)}

    def metadata(self):
        return {'protocol': 'Chat Completions', 'server_version': 'not reported'}

    def _redact(self, value):
        if isinstance(value, str):
            return value.replace(self._api_key, '[REDACTED]') if self._api_key else value
        if isinstance(value, list):
            return [self._redact(v) for v in value]
        if isinstance(value, dict):
            return {self._redact(k): self._redact(v) for k, v in value.items()}
        return value

    def request(self, path, payload=None, timeout=180):
        if path not in ('/models', '/chat/completions'):
            raise ModelError('Route non autorisée')
        headers = {'Content-Type': 'application/json'}
        if self._api_key:
            headers['Authorization'] = 'Bearer ' + self._api_key
        req = urllib.request.Request(self.base_url + path,
                                     data=None if payload is None else json.dumps(payload).encode(), headers=headers)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        try:
            with opener.open(req, timeout=timeout) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ModelError('Réponse trop volumineuse')
            value = json.loads(raw)
            if not isinstance(value, dict) or 'error' in value:
                raise ModelError('Réponse du serveur invalide')
            return self._redact(value)
        except urllib.error.HTTPError as exc:
            messages = {401: 'Authentification refusée : vérifiez la clé d’accès.',
                        403: 'Accès refusé par le serveur.', 404: 'Route introuvable : vérifiez l’adresse de base du serveur.',
                        400: 'Requête refusée : vérifiez le format JSON et la prise en charge de la graine.',
                        422: 'Requête refusée : vérifiez le format JSON et la prise en charge de la graine.',
                        429: 'Limite de requêtes atteinte. Réessayez plus tard.'}
            raise ModelError(messages.get(exc.code, 'Erreur HTTP du serveur compatible.')) from None
        except ModelError:
            raise
        except Exception:
            raise ModelError('Serveur compatible indisponible, délai dépassé ou réponse invalide.') from None

    def models(self):
        data = self.request('/models', timeout=10).get('data')
        if not isinstance(data, list) or any(not isinstance(m, dict) or not isinstance(m.get('id'), str) or not m['id'] for m in data):
            raise ModelError('Liste des modèles invalide.')
        return [{'name': name} for name in dict.fromkeys(m['id'] for m in data)]

    def prepare_request(self, request):
        payload = {'model': request['model'], 'messages': deepcopy(request['messages']),
                   'temperature': request['options']['temperature'], 'max_tokens': request['options']['num_predict'], 'stream': False}
        if self.send_seed:
            payload['seed'] = request['options']['seed']
        if self.output_mode == 'json_schema':
            payload['response_format'] = {'type': 'json_schema', 'json_schema': {'name': 'brechia_response', 'schema': deepcopy(request['format'])}}
        else:
            payload['response_format'] = {'type': 'json_object'}
            payload['messages'][0]['content'] += '\nRequired JSON schema: ' + json.dumps(request['format'], ensure_ascii=False)
        return payload

    def chat(self, payload):
        raw = self.request('/chat/completions', payload)
        choices = raw.get('choices')
        if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
            raise ModelError('Réponse Chat Completions invalide.')
        choice = choices[0]
        message = choice.get('message')
        if not isinstance(message, dict) or message.get('tool_calls') or not isinstance(message.get('content'), str):
            raise ModelError('Réponse Chat Completions invalide.')
        # Only a normal stop is complete; length, refusal and unknown finish reasons are errors.
        return {'done': choice.get('finish_reason') == 'stop', 'done_reason': choice.get('finish_reason'),
                'message': {'content': message['content']}, 'raw_response': raw}
