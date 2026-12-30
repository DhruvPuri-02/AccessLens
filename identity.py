"""Program: AccessLens | Topic: identity boundaries | Approach: one explicit authentication mode per process."""

import os
import secrets
from contextvars import ContextVar
from functools import lru_cache
from time import monotonic
from urllib.parse import urlsplit

import jwt
from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPBasic
from starlette.concurrency import run_in_threadpool

import defense

ROLES = frozenset(
    ["admin", "reviewer", "auditor", "manager", "director", "security", "analyst"]
)
MODE = os.getenv("AUTH_MODE", "demo")
ISSUER = os.getenv("OIDC_ISSUER", "").rstrip("/")
JWKS = os.getenv("OIDC_JWKS", ISSUER + "/protocol/openid-connect/certs")
CLIENT = "accesslens-ui"
AUDIENCE = "accesslens-api"
subject = ContextVar("subject", default=None)
basic = HTTPBasic(auto_error=False)
failures = {}


def validate():
    if MODE not in ("demo", "keycloak"):
        raise RuntimeError("Set AUTH_MODE to demo or keycloak")
    if os.getenv("DEPLOYMENT", "local") != "local" and (
        MODE != "keycloak" or not all(v.startswith("https://") for v in (ISSUER, JWKS))
    ):
        raise RuntimeError("Hosted mode requires Keycloak and HTTPS")
    if MODE == "keycloak":
        u = urlsplit(ISSUER)
        if (
            not u.hostname
            or u.username
            or u.query
            or u.fragment
            or u.path != "/realms/accesslens"
            or (
                u.scheme != "https"
                and not (
                    u.scheme == "http" and u.hostname in {"127.0.0.1", "localhost"}
                )
            )
        ):
            raise RuntimeError("Invalid accesslens realm issuer")
        if (
            JWKS != ISSUER + "/protocol/openid-connect/certs"
            and JWKS
            != "http://keycloak:8080/realms/accesslens/protocol/openid-connect/certs"
        ):
            raise RuntimeError(
                "JWKS must match the configured issuer or local Compose service"
            )


@lru_cache(maxsize=2)
def keys(url):
    return jwt.PyJWKClient(url, timeout=5, lifespan=300)


def verify(token):
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
            raise jwt.InvalidTokenError()
        key = keys(JWKS).get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={
                "require": ["exp", "iat", "sub", "iss", "aud", "azp", "typ", "sid"]
            },
        )
        if (
            not isinstance(claims["sid"], str)
            or not 1 <= len(claims["sid"]) <= 256
            or claims["exp"] - claims["iat"] > 300
        ):
            raise jwt.InvalidTokenError()
        if claims["azp"] != CLIENT or claims["typ"] != "Bearer" or not claims["sub"]:
            raise jwt.InvalidTokenError()
    except jwt.PyJWKClientConnectionError as exc:
        raise HTTPException(503, "Identity provider unavailable") from exc
    except (jwt.PyJWTError, TypeError, ValueError) as exc:
        raise HTTPException(401, "Invalid or expired access token") from exc
    if os.getenv("DEPLOYMENT", "local") != "local":
        factors = claims.get("amr")
        if (
            not isinstance(factors, list)
            or "pwd" not in factors
            or "otp" not in factors
        ):
            raise HTTPException(403, "Sign in again with password and OTP")
    access = claims.get("resource_access")
    client = access.get(CLIENT) if isinstance(access, dict) else None
    roles = client.get("roles") if isinstance(client, dict) else None
    allowed = (
        ROLES.intersection(roles)
        if isinstance(roles, list) and all(isinstance(r, str) for r in roles)
        else set()
    )
    if len(allowed) != 1:
        raise HTTPException(403, "Exactly one AccessLens role is required")
    return next(iter(allowed)), claims["sub"], claims["sid"]


def session_check(connect, sid, principal, closing):
    with connect() as c:
        c.execute(
            "DELETE FROM operator_sessions WHERE seen < now()-interval '24 hours'"
        )
        row = c.execute(
            """
          INSERT INTO operator_sessions(sid,principal,hits,closed) VALUES (%s,%s,1,CASE WHEN %s THEN now() END)
          ON CONFLICT(sid) DO UPDATE SET seen=now(),closed=excluded.closed,
            hits=CASE WHEN operator_sessions.window_start <= now()-interval '1 minute'
                      THEN 1 ELSE LEAST(operator_sessions.hits+1,301) END,
            window_start=CASE WHEN operator_sessions.window_start <= now()-interval '1 minute'
                      THEN now() ELSE operator_sessions.window_start END
          WHERE operator_sessions.principal=excluded.principal
            AND operator_sessions.closed IS NULL
            AND operator_sessions.seen > now()-interval '20 minutes'
            AND operator_sessions.started > now()-interval '8 hours'
          RETURNING hits""",
            (sid, principal, closing),
        ).fetchone()
        if row and row["hits"] > 300 and not closing:
            raise HTTPException(
                429, "Session rate limit reached", headers={"Retry-After": "60"}
            )
        if not row:
            raise HTTPException(401, "Session expired or closed")


async def actor(request: Request):
    if MODE == "keycloak":
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token or len(token) > 16384:
            raise HTTPException(401, "Bearer token required")
        role, sub, sid = await run_in_threadpool(verify, token)
        await run_in_threadpool(
            session_check,
            request.app.state.open_db,
            sid,
            sub,
            request.url.path == "/api/auth/logout" and request.method == "POST",
        )
        request.state.role = role
        subject.set(sub)
        return role
    client = request.client.host if request.client else "local"
    now = monotonic()
    if len(failures) >= 1024:
        for key in list(failures):
            if now - failures[key][-1] >= 60:
                failures.pop(key, None)
        if len(failures) >= 1024 and client not in failures:
            raise HTTPException(429, "Try again later")
    recent = [t for t in failures.get(client, []) if now - t < 60]
    if len(recent) >= 10:
        raise HTTPException(
            429, "Too many sign-in failures", headers={"Retry-After": "60"}
        )
    credentials = await basic(request)
    if credentials:
        name = credentials.username
        password = os.getenv(name.upper() + "_PASSWORD") if name in ROLES else None
        if password and secrets.compare_digest(
            password.encode(), credentials.password.encode()
        ):
            failures.pop(client, None)
            request.state.role = name
            subject.set("demo:" + name)
            return name
        failures[client] = recent + [now]
    raise HTTPException(401, "Invalid demo credentials")


def install(app, open_db):
    defense.configure(app)
    app.state.open_db = open_db

    @app.post("/api/auth/logout", status_code=204)
    def logout(_role: str = Depends(actor)):
        return Response(status_code=204)

    validate()
    origin = ISSUER.split("/realms/")[0] if MODE == "keycloak" else ""

    @app.get("/api/auth/config")
    def config():
        return {
            "mode": MODE,
            "server": origin,
            "realm": "accesslens",
            "clientId": CLIENT,
        }

    @app.middleware("http")
    async def protections(request, call_next):
        response = await defense.observe(request, call_next)
        h = response.headers
        h["X-Frame-Options"] = "DENY"
        h["X-Content-Type-Options"] = "nosniff"
        h["Referrer-Policy"] = "no-referrer"
        h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        h["Cache-Control"] = "no-store"
        if MODE == "keycloak" or request.url.path not in (
            "/docs",
            "/redoc",
            "/docs/oauth2-redirect",
        ):
            h["Content-Security-Policy"] = (
                f"default-src 'self'; connect-src 'self' {origin}; frame-src 'self' {origin}; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; form-action 'self' {origin}".strip()
            )
        if os.getenv("DEPLOYMENT", "local") != "local":
            h["Strict-Transport-Security"] = "max-age=31536000"
        return response
