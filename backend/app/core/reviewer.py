"""Same-origin reviewer access and scoped, bounded Live admissions."""
from collections import deque
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
import hashlib
import hmac
import json
import re
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from fastapi.concurrency import contextmanager_in_threadpool
from starlette.datastructures import Headers
from starlette.requests import HTTPConnection
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from app.db.session import reviewer_database, reviewer_engine

ACCESS_PATH = "/api/reviewer/access"
COOKIE = "__Host-vyaparvoice-review"
CODE = re.compile(r"[A-Za-z0-9_-]{32,96}")
DIGEST = re.compile(r"[a-f0-9]{64}")
DEMO_DATABASE = re.compile(r"vv_review_[0-9]{2}")
PAGES = {"GET": {"/api/health", "/api/products", "/api/ledger", "/api/summary", "/api/reviewer/check"},
         "POST": {"/api/actions/prepare", "/api/actions/confirm", "/api/actions/cancel"}}
LIVE_ROUTES = {"/api/voice/counter", "/api/voice/live"}
LOGIN = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VyaparVoice reviewer access</title><body><main><h1>VyaparVoice reviewer access</h1>
<p>Enter your private review code to open your practice shop.</p>
<form method="post"><label>Review code <input type="password" name="code" required
minlength="32" maxlength="96" autocomplete="off"></label> <button>Open shop</button></form>
</main></body></html>"""


@dataclass(frozen=True)
class Account:
    digest: str
    database: str


class ReviewerAccess:
    def __init__(self, app, *, settings):
        self.app = app
        self.origin = settings.reviewer_origin.rstrip("/")
        origin = urlsplit(self.origin)
        if origin.scheme != "https" or not origin.netloc or origin.path or origin.query or origin.fragment or origin.username:
            raise ValueError("reviewer_origin must be a single HTTPS origin")
        account_map = json.loads(settings.reviewer_accounts.get_secret_value() or "{}")
        if not isinstance(account_map, dict) or not 1 <= len(account_map) <= 16:
            raise ValueError("Configure 1–16 reviewer accounts")
        self.accounts = []
        databases = set()
        for digest, url in account_map.items():
            parsed = make_url(url)
            if (not DIGEST.fullmatch(digest) or parsed.drivername != "postgresql+psycopg"
                    or not DEMO_DATABASE.fullmatch(parsed.database or "")
                    or parsed.username != parsed.database or not parsed.password):
                raise ValueError("Invalid reviewer account configuration")
            host = parsed.host or parsed.query.get("host")
            database = (host, parsed.port, parsed.database)
            if database in databases:
                raise ValueError("Reviewers require distinct dedicated demo databases")
            if not (isinstance(host, str) and host.startswith("/cloudsql/")) and (
                parsed.query.get("sslmode") != "verify-full"
            ):
                raise ValueError("Reviewer databases require a Cloud SQL socket or verify-full TLS")
            databases.add(database)
            self.accounts.append(Account(digest, url))
        self.login_attempts = deque()
        self.requests = {account.digest: deque() for account in self.accounts}
        self.active_live = 0
        self.live_limit = settings.reviewer_live_limit

    def authenticate(self, code):
        if not CODE.fullmatch(code):
            return None
        digest = hashlib.sha256(code.encode("ascii")).hexdigest()
        return next((account for account in self.accounts if hmac.compare_digest(account.digest, digest)), None)

    @staticmethod
    def allow(events, limit):
        now = monotonic()
        while events and now - events[0] >= 60:
            events.popleft()
        if len(events) >= limit:
            return False
        events.append(now)
        return True

    async def login(self, scope, receive, headers):
        if scope["method"] == "GET":
            return HTMLResponse(LOGIN, headers={"Cache-Control": "no-store"})
        if scope["method"] != "POST" or headers.get("origin") != self.origin:
            return Response(status_code=403)
        if not self.allow(self.login_attempts, 40):
            return Response("Too many sign-in attempts. Try again in a minute.", status_code=429)
        if headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
            return Response(status_code=415)
        data = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return Response(status_code=400)
            data.extend(event.get("body", b""))
            if len(data) > 512:
                return Response(status_code=413)
            if not event.get("more_body"):
                break
        code = parse_qs(data.decode("ascii", errors="replace")).get("code", [""])[0]
        if self.authenticate(code) is None:
            return HTMLResponse(LOGIN.replace("<p>Enter", "<p>Invalid review code.</p><p>Enter"), status_code=401,
                                headers={"Cache-Control": "no-store"})
        response = RedirectResponse("/", status_code=303, headers={"Cache-Control": "no-store"})
        response.set_cookie(COOKIE, code, secure=True, httponly=True, samesite="strict", max_age=28_800)
        return response

    @contextmanager
    def admit(self, database):
        engine = reviewer_engine(database)
        with engine.connect() as lock, lock.begin():
            if not lock.scalar(text("SELECT pg_try_advisory_xact_lock(71490831)")):
                yield False
                return
            with engine.begin() as quota:
                used = quota.scalar(text("""
                    INSERT INTO reviewer_live_budget (id, used) VALUES (1, 1)
                    ON CONFLICT (id) DO UPDATE SET used = reviewer_live_budget.used + 1
                    WHERE reviewer_live_budget.used < :limit RETURNING used
                """), {"limit": self.live_limit})
            yield used is not None

    @asynccontextmanager
    async def live_admission(self, database):
        async with contextmanager_in_threadpool(self.admit(database)) as allowed:
            yield allowed

    @staticmethod
    async def live_limit_notice(send):
        await send({"type": "websocket.accept"})
        await send({"type": "websocket.send", "text": json.dumps({
            "type": "error", "message": "Live checkout is busy or this review code has reached its session allowance."
        })})
        await send({"type": "websocket.close", "code": 1013})

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return
        path = scope["path"]
        headers = Headers(scope=scope)
        websocket = scope["type"] == "websocket"
        if not websocket and path == ACCESS_PATH:
            response = await self.login(scope, receive, headers)
            await response(scope, receive, send)
            return
        account = self.authenticate(HTTPConnection(scope).cookies.get(COOKIE, ""))
        if websocket:
            if account is None or path not in LIVE_ROUTES or headers.get("origin") != self.origin:
                await send({"type": "websocket.close", "code": 1008})
                return
        elif account is None:
            await JSONResponse({"detail": "Reviewer sign-in required"}, status_code=401)(scope, receive, send)
            return
        elif path not in PAGES.get(scope["method"], set()):
            await Response(status_code=404)(scope, receive, send)
            return
        elif scope["method"] != "GET" and headers.get("origin") != self.origin:
            await Response(status_code=403)(scope, receive, send)
            return
        if not self.allow(self.requests[account.digest], 120):
            if websocket:
                await self.live_limit_notice(send)
            else:
                await Response(status_code=429)(scope, receive, send)
            return
        if not websocket and path == "/api/reviewer/check":
            await Response(status_code=204)(scope, receive, send)
            return
        token = reviewer_database.set(account.database)
        try:
            if not websocket:
                await self.app(scope, receive, send)
                return
            if self.active_live >= 2:
                await self.live_limit_notice(send)
                return
            self.active_live += 1
            try:
                async with self.live_admission(account.database) as allowed:
                    if allowed:
                        await self.app(scope, receive, send)
                    else:
                        await self.live_limit_notice(send)
            except SQLAlchemyError:
                await send({"type": "websocket.close", "code": 1011})
            finally:
                self.active_live -= 1
        finally:
            reviewer_database.reset(token)
