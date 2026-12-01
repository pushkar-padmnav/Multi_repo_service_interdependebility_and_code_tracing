"""Per-user model choice and Anthropic API key.

Only Claude models can be picked in the UI for now. The key is stored encrypted (Fernet, key derived from
SECRET_KEY) and is never sent back to the browser; only its last 4 characters are shown.
A user who has set nothing runs with the server's .env settings, as before.
"""
import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken

from .config import LLM_MODEL, LLM_PROVIDER, SECRET_KEY

CLAUDE_MODELS = [
    {"id": "claude-opus-5-5", "label": "Claude Opus 5.5", "note": "most capable; slowest and highest cost"},
    {"id": "claude-sonnet-5-5", "label": "Claude Sonnet 5.5", "note": "balanced; recommended"},
    {"id": "claude-haiku-5-5", "label": "Claude Haiku 5.5", "note": "fastest and lowest cost"},
]
MODEL_IDS = {m["id"] for m in CLAUDE_MODELS}
DEFAULT_MODEL = LLM_MODEL if LLM_PROVIDER == "anthropic" and LLM_MODEL in MODEL_IDS else "claude-sonnet-5-5"

_fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(("mri-llm-key:" + SECRET_KEY).encode()).digest()))


def encrypt(key: str) -> str:
    return _fernet.encrypt(key.encode()).decode()


def decrypt(token: str | None) -> str | None:
    if not token: return None
    try:
        return _fernet.decrypt(token.encode()).decode()
    except InvalidToken:   # SECRET_KEY changed since the key was saved
        return None


def resolve(user) -> dict:
    """What a run for this user uses: {provider, model, api_key (None = take it from the environment), key_source}."""
    own_key = decrypt(getattr(user, "llm_key_enc", None))
    own_model = getattr(user, "llm_model", None)
    if own_key or own_model:
        env_key = os.getenv("ANTHROPIC_API_KEY") or None
        return {"provider": "anthropic", "model": own_model or DEFAULT_MODEL, "api_key": own_key or env_key,
                "key_source": "yours" if own_key else ("server" if env_key else "none")}
    env_key_name = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY",
                    "openrouter": "OPENROUTER_API_KEY", "mistral": "MISTRAL_API_KEY"}.get(LLM_PROVIDER)
    has_env_key = bool(os.getenv(env_key_name)) if env_key_name else True   # bedrock etc. use their own credentials
    return {"provider": LLM_PROVIDER, "model": LLM_MODEL, "api_key": None,
            "key_source": "server" if has_env_key else "none"}


def check_key(api_key: str, model: str) -> str | None:
    """Ask Anthropic about the model with this key (a free call). Returns an error message, or None if it is fine.
    Network problems are not treated as a bad key."""
    import anthropic
    try:
        anthropic.Anthropic(api_key=api_key, timeout=15, max_retries=1).models.retrieve(model)
        return None
    except anthropic.AuthenticationError:
        return "Anthropic rejected this API key. Check that you copied the whole key."
    except anthropic.PermissionDeniedError:
        return "This API key is not allowed to use the Anthropic API (permission denied)."
    except anthropic.NotFoundError:
        return f"This API key cannot use {model}. Pick another model or check your Anthropic account."
    except anthropic.APIConnectionError:
        return None
    except anthropic.APIStatusError as e:
        return None if e.status_code >= 500 or e.status_code == 429 else f"Anthropic returned an error ({e.status_code})."
