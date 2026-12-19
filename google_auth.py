"""Sign in with Google: OpenID Connect authorization code flow with PKCE, standard library only."""
import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

CLIENT_ID = os.environ.get("DD_GOOGLE_CLIENT_ID", "").strip()
CLIENT_SECRET = os.environ.get("DD_GOOGLE_CLIENT_SECRET", "").strip()
ENABLED = bool(CLIENT_ID and CLIENT_SECRET)
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
ISSUERS = ("accounts.google.com", "https://accounts.google.com")
STATE_AGE = 600       # seconds a sign-in may take
MAX_PENDING = 1000

_pending = {}
_lock = threading.Lock()


class AuthError(Exception):
    """code maps to e_<code> in static/i18n.js."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def start(redirect_uri, **info):
    """Return (state, URL to send the browser to). info comes back from finish()."""
    state, verifier, now = secrets.token_urlsafe(24), secrets.token_urlsafe(48), time.time()
    with _lock:
        for key in [k for k, v in _pending.items() if v["expires"] < now]:
            del _pending[key]
        if len(_pending) >= MAX_PENDING:
            raise AuthError("google_busy")
        _pending[state] = {"verifier": verifier, "expires": now + STATE_AGE, "info": info}
    query = urllib.parse.urlencode({
        "client_id": CLIENT_ID, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": "openid email", "state": state, "prompt": "select_account",
        "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()), "code_challenge_method": "S256",
    })
    return state, f"{AUTH_URL}?{query}"


def cancel(state):
    with _lock:
        _pending.pop(state, None)


def finish(state, code, redirect_uri):
    """Trade the code for an ID token. Returns (info given to start, {"sub", "email"})."""
    with _lock:
        pending = _pending.pop(state, None)
    if not pending or pending["expires"] < time.time():
        raise AuthError("google_expired")
    body = urllib.parse.urlencode({
        "code": code, "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, "redirect_uri": redirect_uri,
        "grant_type": "authorization_code", "code_verifier": pending["verifier"],
    }).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=body), timeout=15) as r:
            tokens = json.load(r)
        # The ID token comes straight from Google's token endpoint over HTTPS, so its
        # signature does not need checking (OpenID Connect Core 1.0, section 3.1.3.7)
        part = tokens["id_token"].split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError, TypeError):
        raise AuthError("google_failed")
    if (claims.get("iss") not in ISSUERS or claims.get("aud") != CLIENT_ID
            or not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < time.time() or not claims.get("sub")):
        raise AuthError("google_failed")
    email = str(claims.get("email") or "")[:200] if claims.get("email_verified") else ""
    return pending["info"], {"sub": str(claims["sub"]), "email": email}
