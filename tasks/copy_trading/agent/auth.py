"""Single-owner native OAuth. Credentials are never accepted from other apps."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib import error, parse, request

ISS = "https://auth.openai.com"
API = "https://api.openai.com/v1"
SCOPE = "chatgpt.tokens.use.direct"
SCOPES = "openid profile email offline_access resource.invoke " + SCOPE
# Keep the app identity identical in both independently runnable tasks.
SERVICE = "org.memebench.app"
NAME = "MEMEBench"


class Stop(RuntimeError):
    """Only fixed, credential- and payload-free diagnostic strings."""


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def remote(url, data=None, headers=None, *, timeout=90):
    if parse.urlsplit(url).netloc not in ("auth.openai.com", "api.openai.com") or not url.startswith("https://"):
        raise Stop("Unexpected origin")
    op = request.build_opener(request.ProxyHandler({}), NoRedirect())
    try:
        return op.open(request.Request(url, data, headers or {}), timeout=timeout)
    except error.HTTPError as e:
        e.close()
        raise Stop(f"OpenAI returned HTTP {e.code}; stopped (no retry or fallback)") from None


def fetch_json(url, data=None, headers=None):
    with remote(url, data, headers) as r:
        body = r.read(1024 * 1024 + 1)
    if len(body) > 1024 * 1024:
        raise Stop("Response exceeded limit")
    return json.loads(body)


class Vault:
    """An explicit native backend only. Never fall back to a plaintext keyring."""
    def __init__(self, service=SERVICE):
        self.service = service
        if sys.platform == "darwin":
            from keyring.backends.macOS import Keyring
        elif sys.platform.startswith("linux"):
            from keyring.backends.SecretService import Keyring
        else:
            raise Stop("Use macOS Keychain or user-owned Linux Secret Service")
        self.store = Keyring()

    def get(self, key):
        raw = self.store.get_password(self.service, key)
        return json.loads(raw) if raw is not None else None

    def put(self, key, value):
        self.store.set_password(self.service, key, json.dumps(value))


def callback(params, state, registered):
    if not all(len(v) == 1 for v in params.values()) or not hmac.compare_digest(params.get("state", [""])[0], state):
        raise Stop("OAuth state mismatch")
    if "error" in params:
        raise Stop("Authorization declined or failed")
    cid = params.get("client_id", [registered])[0]
    if not cid or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", cid) or cid == "dynamic_agent_client" or registered and registered != cid:
        raise Stop("Unexpected callback client ID")
    code = params.get("code", [""])[0]
    if not code:
        raise Stop("Missing authorization code")
    return cid, code


def listen(params, state, registered, no_open=False):
    import webbrowser
    result = []
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(5)  # Bound a stalled local connection.
            super().setup()
        def log_message(self, *_args):
            pass  # default handler would log the code and state
        def do_GET(self):
            uri = parse.urlsplit(self.path)
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}" or uri.scheme or uri.netloc or uri.path != "/auth/callback":
                self.send_error(404); return
            try:
                answer = callback(parse.parse_qs(uri.query, max_num_fields=16), state, registered)
            except (Stop, ValueError) as e:
                if isinstance(e, Stop) and str(e) == "Authorization declined or failed":
                    result.append(e)
                self.send_error(400, "Authorization not accepted"); return
            result.append(answer)
            self.send_response(200); self.send_header("Cache-Control", "no-store"); self.end_headers()
            self.wfile.write(b"Return to MEMEBench. You may close this page.")
    wanted = os.environ.get("MEMEBENCH_OAUTH_CALLBACK_PORT")
    if wanted is not None and (not re.fullmatch(r"[0-9]{4,5}", wanted) or not 1024 <= int(wanted) <= 65535):
        raise Stop("Invalid MEMEBench OAuth callback port")
    port = int(wanted) if wanted is not None else 0
    try:
        httpd = HTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        raise Stop("Could not bind the local MEMEBench OAuth callback") from None
    with httpd as srv:
        redirect = f"http://127.0.0.1:{srv.server_port}/auth/callback"
        url = ISS + "/api/accounts/authorize?" + parse.urlencode(dict(params, redirect_uri=redirect))
        # Display registration URL only to the human at the terminal, not a job log.
        if not sys.stdin.isatty() or not sys.stderr.isatty():
            raise Stop("Start OAuth in your own interactive terminal")
        if no_open:
            print("Continue with ChatGPT (browser must reach the local callback):\n" + url, file=sys.stderr)
        elif not webbrowser.open(url):
            raise Stop("Browser unavailable; rerun login --no-open")
        end = time.monotonic() + 180
        srv.timeout = 1
        while not result and time.monotonic() < end:
            srv.handle_request()
    if not result: raise Stop("Authorization timed out")
    if isinstance(result[0], Stop): raise result[0]
    return (*result[0], redirect)


def identity(token, cid, nonce, get=fetch_json):
    import jwt  # vetted JWT and RSA implementation, not an unsigned decode
    meta = get(ISS + "/.well-known/openid-configuration")
    uri = meta["jwks_uri"]
    if meta["issuer"] != ISS or not uri.startswith(ISS + "/"):
        raise Stop("Discovery issuer or key endpoint mismatch")
    head = jwt.get_unverified_header(token)
    keys = [k for k in get(uri)["keys"] if k.get("kid") == head.get("kid") and k.get("kty") == "RSA"
            and k.get("use", "sig") == "sig" and k.get("alg","RS256") == "RS256"]
    if len(keys) != 1 or head.get("alg") != "RS256": raise Stop("Invalid signing key")
    claims = jwt.decode(token, jwt.PyJWK.from_dict(keys[0]).key, algorithms=["RS256"], issuer=ISS,
                        audience=cid, options={"require":["iss","sub","exp","iat","aud","nonce"]})
    if (not hmac.compare_digest(claims["nonce"], nonce) or not isinstance(claims["sub"],str)
        or not claims["sub"] or claims.get("azp",cid) != cid
        or isinstance(claims["aud"],list) and len(claims["aud"]) > 1 and claims.get("azp") != cid):
        raise Stop("ID token claims did not match this registration")
    return claims["sub"]


def login(vault, *, no_open=False, reconsent=False, name=NAME, browser=listen, post=fetch_json, verify=identity):
    # One registration per app installation/profile. Serialize operator sign-ins.
    saved = vault.get("profile") or {}
    host = vault.get("host")
    if not host:
        host = "urn:uuid:" + str(uuid.uuid4())
        vault.put("host", host)
    cid = saved.get("client_id")
    state, nonce, verifier = (secrets.token_urlsafe(48) for _ in range(3))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    params = dict(client_id=cid or "dynamic_agent_client", ext_agent_host_id=host, response_type="code",
                  scope=SCOPES, resource=API, state=state, nonce=nonce, code_challenge=challenge,
                  code_challenge_method="S256")
    if not cid: params["agent_name_hint"] = name
    if reconsent: params["prompt"] = "consent"
    issued, code, redirect = browser(params, state, cid, no_open)
    if not cid:
        # Keep just the registration if exchange fails or the code expires.
        vault.put("profile", {"client_id":issued})
    token = post(ISS + "/api/accounts/oauth/token", parse.urlencode(dict(grant_type="authorization_code",
            client_id=issued, code=code, code_verifier=verifier, redirect_uri=redirect, resource=API)).encode(),
            {"Content-Type":"application/x-www-form-urlencoded"})
    sub = verify(token["id_token"], issued, nonce)
    if saved.get("sub",sub) != sub or cid and issued != cid:
        raise Stop("Returning registration identity changed")
    vault.put("profile", {"client_id":issued,"sub":sub})
    scopes = (token.get("scope") or "").split()
    if (SCOPE not in scopes or str(token.get("token_type","")).lower() != "bearer" or not token.get("access_token")
            or type(token.get("expires_in")) is not int or token["expires_in"] <= 0):
        raise Stop("Plan permission not granted or unusable access token")
    # The short smoke does not need unattended/offline refresh. Discard the
    # refresh token and ID token; reauthorize the same client on expiry.
    vault.put("profile", dict(client_id=issued, sub=sub, scopes=scopes, access=token["access_token"],
                              expires=time.time()+token["expires_in"]))


def credential(mode, *, env, vault=None):
    if mode == "api-key":
        if not env.get("OPENAI_API_KEY"): raise Stop("Explicit API-key mode requires OPENAI_API_KEY")
        return env["OPENAI_API_KEY"]
    if mode != "oauth": raise Stop("Unknown authentication mode")
    saved = (vault if vault is not None else Vault()).get("profile") or {}
    if SCOPE not in saved.get("scopes",[]) or saved.get("expires",0) < time.time()+60 or not saved.get("access"):
        raise Stop("Run login and grant ChatGPT plan usage first")
    return saved["access"]
