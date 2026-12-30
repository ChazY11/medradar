"""Access gate for the public Radar alpha.

This is the only thing standing between the internet and a read-only intelligence database, so
it is deliberately small, explicit and testable:

* **authentication.** HTTP Basic over TLS, verified against a PBKDF2-SHA256 hash. No plaintext
  password is stored in a unit file, in the repository or in a log line.
* **route allowlist.** Only the Radar SPA routes and the read-only Radar API are reachable.
  Everything else - the workbench API, exports, review actions, the OpenAPI schema - returns
  404, not 403: an unauthenticated scanner learns nothing about what exists.
* **read-only methods.** GET/HEAD only. The Radar API is read-only by construction; the gate
  enforces it as well so a future write route cannot become public by accident.
* **failure rate limit.** Repeated wrong credentials from one address are locked out for a
  window, which is what makes a short password guessable-in-principle but not in practice.
* **response headers.** Sent on every response, including 401/404.

It is WSGI/ASGI middleware rather than a reverse-proxy rule so that the allowlist is covered by
the repository's tests. The proxy in front of it terminates TLS and forwards the real client
address; ``trust_proxy`` is only enabled when the listener is bound to loopback behind it.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import logging
import os
import re
import threading
import time
from collections import defaultdict, deque
from typing import Any, Callable

from .export_budget import ExportBudget

LOGGER = logging.getLogger("medradar.radar.alpha")

REALM = "MedRadar Radar Alpha"
HASH_SCHEME = "pbkdf2_sha256"
DEFAULT_ITERATIONS = 240_000

#: Pages the alpha exposes. React Router renders these; the document is the SPA index.
PUBLIC_PAGES = frozenset({"/", "/device", "/device/", "/map", "/map/",
                          "/topic", "/topic/", "/company", "/company/",
                            # Round 36: an expert page. A trial registration names people, and the
                            # company page links each name here; without this line the link 404s.
                            "/person", "/person/",
                          "/daily", "/daily/", "/intel", "/intel/", "/compare", "/compare/", "/download",
                  # Round 383, founder directive 004: MedRadar Voices - what the industry builders are
                  # thinking. Without these two lines the page is built, linked and answers 404, which is
                  # exactly how /areas was invisible for twenty minutes (round 63).
                  "/voices", "/voices/", "/paper", "/paper/", "/areas", "/areas/", "/area", "/area/",
# /search is a redirector the front page posts to; without it the one-box front door 401s.
"/search", "/search/",
                  # PHASE III (2026-12-29): full event library + identifier trace (P0 recall audit).
                  "/event-library", "/event-library/",
                  # Round 63: the four-lane answer page the one box can hand off to.
                  "/answer", "/answer/",
                  # Operator state: gated like everything else, and linked from /sources.
                  "/ops", "/ops/",
                  # PHASE III (2026-12-29): internal intelligence audit centre - reaches the route, which enforces its own token.
                  "/ops/intel-audit",
                  # Round 177: a product code is the FDA's own analytic unit, so it got a page - and the gate must know it.
                  "/code", "/code/",
                  # Round 305: the ten groups on one screen, drawn by the browser. **Without this line the page
                  # answers 404 to everyone, credentials included** - the gate 404s unlisted paths on purpose,
                  # so a page added without its allowlist entry is invisible rather than unauthorised. That is
                  # how /areas answered 404 for twenty minutes after it was built and deployed.
                  "/groups", "/groups/",
                  # The 510(k) lineage page: a read-only view of regulatory continuity claims.
                  "/lineage", "/lineage/",
                  # Who is developing what right now.
                  "/trials", "/trials/",
                          "/sources", "/sources/",
                          # The list of papers we know and cannot read; reachable from /sources.
                          "/preprints", "/preprints/",
                          # Round 81: "/radar/live" was listed here and had no route - a dead pointer in the page and a
                          # dead entry in the gate. Removed from both; the page now says there is no second view.
                          "/radar", "/radar/", "/radar/technology-map",
                          "/radar/technology-map/",
                  # Round 726 (EVOLUTION-002 R8): the research records. Measured before this line: the routes
                  # existed and `/research` answered **404**, because this gate 404s an unlisted path on purpose
                  # ("invisible rather than unauthorised"). The subject pages are matched by prefix, so a new
                  # record needs no gate change.
                  "/research", "/research/",
                  # HERMES Research Center: deep-research library index and report pages.
                  "/library", "/library/", "/directory", "/directory/", "/discover", "/discover/",
                  # Round 731 (R12): the R&D-direction briefs. Same trap as /research one round earlier: the
                  # routes exist, the gate does not list them, and every reader gets a 404.
                  "/watch", "/watch/",
                  # PHASE II (2026-12-23): the product-line page. Without this entry its route exists and every
                  # reader gets 404 — the gate 404s unlisted paths on purpose.
                  "/line", "/line/",
                  # PHASE II: research pages (claims / pricing / surgery) — gate 404s unlisted paths.
                  "/claims", "/claims/", "/pricing", "/pricing/", "/surgery", "/surgery/",
                  "/flagship", "/flagship/", "/scholar", "/scholar/", "/scholar/similar", "/scholar/relations", "/demo", "/demo/"})
#: Exact non-page paths that the app itself needs.
PUBLIC_EXACT = frozenset({
    "/favicon.svg",
    "/favicon.ico",
    "/api/meta",
    # Round 58: the outside observer's reading, so a monitor can poll it without parsing the
    # page. Unauthenticated on purpose - it exposes this site's own availability, which is
    # already public. The POST beside it keeps its token; only the read is open.
    "/api/outside-beacon",
})
#: Liveness probe: no data, no database access. Unauthenticated so a proxy or an operator's
#: monitoring check does not have to hold the alpha credentials.
#: 爬虫 UA 片段。只列**确定会抓导出**的那批；匹配不到就照常放行，误伤比漏放更难解释。
CRAWLER_TOKENS = (
    "gptbot", "ccbot", "chatgpt-user", "claudebot", "anthropic-ai", "perplexitybot",
    "bytespider", "amazonbot", "applebot", "googlebot", "bingbot", "yandexbot",
    "semrushbot", "ahrefsbot", "dotbot", "petalbot", "mj12bot", "dataforseo",
)

ROBOTS_TXT = b"""# MedRadar \xe5\x85\xac\xe5\xbc\x80\xe8\xaf\xbb\xe5\x8f\x96\xef\xbc\x9a\xe9\xa1\xb5\xe9\x9d\xa2\xe5\x8f\xaf\xe4\xbb\xa5\xe8\xaf\xbb\xef\xbc\x8c\xe5\xaf\xbc\xe5\x87\xba\xe6\x8e\xa5\xe5\x8f\xa3\xe4\xb8\x8d\xe5\x8f\xaf\n"""
ROBOTS_TXT = """User-agent: *
# 页面可以读；导出与 API 不行——一次导出是几 MB、几秒的工作，抓它会把读者挤掉。
Disallow: /download
Disallow: /api/
Crawl-delay: 2

# 24 小时 14,771 次导出请求来自这一个 UA，单次最长 30 秒。不做读者，做负担。
User-agent: GPTBot
Disallow: /

User-agent: CCBot
Disallow: /
""".encode("utf-8")

def build_sitemap_xml(base_url: str = "https://medradar.icu") -> bytes:
    """Build sitemap.xml for reader pages, original flagship and factory verified dossiers."""
    from xml.sax.saxutils import escape

    base = base_url.rstrip("/")
    paths = ["/", "/flagship", "/daily", "/library", "/directory", "/map", "/areas", "/compare", "/lineage", "/trials", "/sources", "/radar"]
    try:
        from .flagship_pages import SLUGS as _FLEET_SLUGS

        paths += ["/flagship/" + str(slug) for slug in _FLEET_SLUGS.values()]
    except Exception:  # noqa: BLE001
        pass
    try:
        from .factory_verified_data import INDEX as _FACTORY_INDEX

        paths += ["/flagship/" + str(row.get("slug")) for row in (_FACTORY_INDEX.get("rows") or []) if row.get("slug")]
    except Exception:  # noqa: BLE001
        pass
    urls = "".join(f"<url><loc>{escape(base + path)}</loc></url>" for path in dict.fromkeys(paths))
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
            "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">" + urls + "</urlset>").encode("utf-8")


ROBOTS_TXT = ROBOTS_TXT + b"Sitemap: https://medradar.icu/sitemap.xml\n"


EXPORT_REFUSED = """This is an export endpoint, not a page.

Exports are generated per request and cost seconds of CPU each; automated crawlers
were measured pulling 14,771 of them in 24 hours and starving the readers. Pages are
open - /download and /api are not.

If you are a human and you need the data, ask the operator for a copy.
""".encode("utf-8")


def _user_agent(scope: dict[str, Any]) -> str:
    for key, value in scope.get("headers") or []:
        if key.lower() == b"user-agent":
            try:
                return value.decode("latin-1")
            except Exception:
                return ""
    return ""


def _crawler_name(scope: dict[str, Any]) -> str:
    """返回命中的爬虫片段（空串 = 不是爬虫）。**按 UA 判断，不按来源 IP**：爬虫会换 IP，UA 换起来贵。"""
    ua = _user_agent(scope).lower()
    if not ua:
        return ""
    for token in CRAWLER_TOKENS:
        if token in ua:
            return token
    return ""


OPEN_PATHS = frozenset({"/healthz"})
#: Read-only API namespaces. Everything not listed here is invisible.
# Round 392: the one stylesheet. Without this prefix every page loads unstyled, because the
# gate 404s unlisted paths on purpose.
PUBLIC_PREFIXES = ("/api/radar/", "/api/scholar/", "/intel/", "/daily/", "/event-library/", "/voices/", "/static/", "/research/", "/library/", "/watch/", "/flagship/")  # 情报台的单条报道路径；渲染器自己会 404 到索引页，不泄漏任何未发布记录
#: Vite emits a flat build: index-<hash>.js / index-<hash>.css next to index.html.
PUBLIC_ASSET = re.compile(r"^/index-[A-Za-z0-9_-]+\.(?:js|css)$")
SAFE_METHODS = frozenset({"GET", "HEAD"})
#: Machine observer POST with its own shared token (checked inside the endpoint).
#: Exact path+method only; the gate's general read-only rule stays for every other POST.
SELF_AUTHENTICATED_POSTS = frozenset({"/api/outside-beacon"})

SECURITY_HEADERS = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"same-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
)

#: A hashed build asset never changes under its own name; re-downloading 557 KB of JS on every
#: navigation was a large part of the measured mobile cold start.
_ASSET_PATH = re.compile(r"^/assets/.+-[A-Za-z0-9_-]{6,}\.(?:js|css|woff2?|png|jpe?g|svg|webp)$")
_STATIC_EXT = re.compile(r"^/[^/]+\.(?:svg|png|ico|webmanifest|txt|map)$")

#: Round 392, 20-round page-performance block. `pages.py` moved its 16 KB stylesheet out of every page body to
#: `/static/app.css?v=<digest>`, so a browser can fetch it once instead of on every navigation. Measured 2026-12-07:
#: the route returned 200 with the right bytes and `cache-control: no-store` - this function's default - so the
#: browser re-downloaded it on every page and the extraction bought nothing. The `?v=` token is a content digest, so
#: a changed stylesheet changes the URL; that is what makes a year-long `immutable` safe.
#:
#: `private` rather than `public`, matching the two rules above: the alpha gate sits in front of every path, so a
#: shared cache must not store the response for someone who has not authenticated.
_STATIC_HASHED = re.compile(r"^/static/[^/]+\.[a-z]+$")

# Round 154: official flagship product images are static, unhashed assets; allow short private caching.
_FLAGSHIP_ASSET = re.compile(r"^/flagship/assets/(?:[A-Za-z0-9._-]+/)*[A-Za-z0-9._-]+\.(?:png|jpe?g|svg|webp)$")

# Round 156: verified dossier PDFs are static reports; allow short private caching.
_FLAGSHIP_REPORT = re.compile(r"^/flagship/[A-Za-z0-9._-]+/report\.pdf$")


def cache_policy(path: str) -> bytes:
    # A query string is part of the request path and not part of the file name, so match on the stem.
    path = path.split("?", 1)[0]
    if _ASSET_PATH.match(path):
        return b"private, max-age=31536000, immutable"
    if _FLAGSHIP_REPORT.match(path):
        return b"private, max-age=86400"
    if _FLAGSHIP_ASSET.match(path):
        return b"private, max-age=86400"
    if _STATIC_HASHED.match(path):
        return b"private, max-age=31536000, immutable"
    if _STATIC_EXT.match(path):
        return b"private, max-age=86400"
    if path == "/api/radar/my-radar/history":
        return b"public, max-age=300"
    return b"no-store"


def hash_password(password: str, *, iterations: int = DEFAULT_ITERATIONS) -> str:
    """Encode a password as ``pbkdf2_sha256$iterations$salt$digest`` (hex)."""
    if not password or len(password) < 12:
        raise ValueError("the alpha password must be at least 12 characters")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    return f"{HASH_SCHEME}${int(iterations)}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    """Constant-time verification of an encoded password. A malformed hash never authenticates."""
    try:
        scheme, iterations, salt_hex, digest_hex = str(encoded).split("$", 3)
        if scheme != HASH_SCHEME:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", str(password).encode("utf-8"), salt, int(iterations))
    except (ValueError, binascii.Error):
        return False
    return hmac.compare_digest(actual, expected)


#: Old workbench addresses. A bookmark to one of these should not show a bare 404: the public
#: alpha only serves the Radar pages, so GET redirects to the live feed. These paths are public
#: product routes, not secrets, so naming them here reveals nothing.
LEGACY_PAGES = frozenset({
    "/brief", "/organizations", "/events", "/compare", "/sources", "/data-status",
    "/devices", "/review",
})


def legacy_redirect_target(path: str) -> str | None:
    """A path that should 302 to the live feed, or ``None``."""
    if path in LEGACY_PAGES:
        return "/radar"
    if path.startswith(("/organizations/", "/events/", "/devices/")):
        return "/radar"
    return None


def path_allowed(path: str) -> bool:
    """The allowlist, as one pure function so it can be tested directly."""
    if path in PUBLIC_PAGES or path in PUBLIC_EXACT or path in OPEN_PATHS:
        return True
    if path.startswith(PUBLIC_PREFIXES):
        # The API namespace itself, not a path-traversal trick through it.
        return ".." not in path and "\\" not in path
    return bool(PUBLIC_ASSET.match(path))


class RequestLimiter:
    """Per-address request budget for the anonymous public entry.

    Round 170. With the credential prompt off by the operator's instruction, one client can ask for every page in a loop; the app renders
    each page from SQLite and a burst is a denial of service against a 2-core box, not a scraping nuisance. This is a sliding window, not
    a lockout: exceeding it answers 429 with a Retry-After and the client is free again as soon as the window moves.

    Loopback never counts - the health probes, the warm-up and the tests are all local and are not "the internet".
    """

    def __init__(self, per_minute: int = 90, *, window: float = 60.0, exempt: tuple[str, ...] = ()) -> None:
        self.per_minute = max(1, int(per_minute))
        self.window = float(window)
        self.exempt = tuple(exempt)
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _exempt(self, address: str) -> bool:
        return any(address.startswith(prefix) for prefix in self.exempt)

    def check(self, address: str, *, now: float | None = None) -> float:
        """Return 0 when allowed, or the seconds the caller should wait."""
        if self._exempt(address):
            return 0.0
        stamp = time.monotonic() if now is None else now
        with self._lock:
            window = self._hits[address]
            while window and stamp - window[0] > self.window:
                window.popleft()
            if len(window) >= self.per_minute:
                return max(0.0, self.window - (stamp - window[0]))
            window.append(stamp)
            return 0.0


class FailureLimiter:
    """Per-address failures inside a window, with a lockout once the budget is spent."""

    def __init__(self, *, max_failures: int = 10, window_seconds: float = 600.0,
                 lockout_seconds: float = 900.0, max_addresses: int = 4096) -> None:
        self.max_failures = int(max_failures)
        self.window_seconds = float(window_seconds)
        self.lockout_seconds = float(lockout_seconds)
        self.max_addresses = int(max_addresses)
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    def locked(self, address: str, *, now: float | None = None) -> float:
        """Seconds remaining in the lockout, or 0 when the address may try again."""
        moment = time.monotonic() if now is None else now
        with self._lock:
            until = self._locked_until.get(address, 0.0)
            if until <= moment:
                self._locked_until.pop(address, None)
                return 0.0
            return round(until - moment, 1)

    def record_failure(self, address: str, *, now: float | None = None) -> bool:
        """Record a failure. Returns True when this failure triggered a lockout."""
        moment = time.monotonic() if now is None else now
        with self._lock:
            if len(self._failures) > self.max_addresses:
                # Bound memory: drop the oldest half rather than grow without limit.
                for stale in list(self._failures)[: self.max_addresses // 2]:
                    self._failures.pop(stale, None)
                    self._locked_until.pop(stale, None)
            bucket = self._failures[address]
            bucket.append(moment)
            while bucket and moment - bucket[0] > self.window_seconds:
                bucket.popleft()
            if len(bucket) >= self.max_failures:
                self._locked_until[address] = moment + self.lockout_seconds
                bucket.clear()
                return True
            return False

    def record_success(self, address: str) -> None:
        with self._lock:
            self._failures.pop(address, None)
            self._locked_until.pop(address, None)


def _client_address(scope: dict[str, Any], *, trust_proxy: bool) -> str:
    headers = {key.lower(): value for key, value in scope.get("headers") or []}
    if trust_proxy:
        forwarded = headers.get(b"cf-connecting-ip") or headers.get(b"x-real-ip")
        if forwarded:
            return forwarded.decode("latin-1").strip()
        chain = headers.get(b"x-forwarded-for")
        if chain:
            return chain.decode("latin-1").split(",")[0].strip()
    client = scope.get("client") or ("unknown", 0)
    return str(client[0] or "unknown")


def _basic_credentials(scope: dict[str, Any]) -> tuple[str, str] | None:
    for key, value in scope.get("headers") or []:
        if key.lower() != b"authorization":
            continue
        text = value.decode("latin-1").strip()
        if not text.lower().startswith("basic "):
            return None
        try:
            decoded = base64.b64decode(text[6:].strip(), validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            return None
        username, separator, password = decoded.partition(":")
        if not separator:
            return None
        return username, password
    return None


def _cookies(scope: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in scope.get("headers") or []:
        if key.lower() != b"cookie":
            continue
        for part in value.decode("latin-1").split(";"):
            name, separator, item = part.strip().partition("=")
            if separator and name:
                out[name] = item
    return out


"""Session cookie: proof that this browser already passed the PBKDF2 check.

Basic auth makes the client send the password on *every* request, including every script and
API call. Verifying a 240k-iteration PBKDF2 hash per request is ~0.1 s of CPU on a single event
loop; a phone page load with twenty requests spent seconds hashing and blocked everything else.
The cookie is an HMAC over (user, expiry) with a server-side secret, so it is cheap to verify and
cannot be forged; it never contains the password.
"""
_SESSION_COOKIE = "medradar_alpha_session"
_SESSION_TTL_SECONDS = 12 * 3600
_SESSION_MAX_AGE = _SESSION_TTL_SECONDS


def _session_signature(secret: bytes, payload: str) -> str:
    return hmac.new(secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def issue_session(secret: bytes, username: str, *, now: float | None = None) -> str:
    moment = time.time() if now is None else now
    expires = int(moment) + _SESSION_TTL_SECONDS
    payload = f"{username}|{expires}"
    return f"{payload}|{_session_signature(secret, payload)}"


def session_valid(secret: bytes, token: str | None, username: str,
                  *, now: float | None = None) -> bool:
    if not token:
        return False
    parts = token.split("|")
    if len(parts) != 3:
        return False
    user, expires_raw, signature = parts
    if not hmac.compare_digest(user, username):
        return False
    try:
        expires = int(expires_raw)
    except ValueError:
        return False
    moment = time.time() if now is None else now
    if expires < moment:
        return False
    return hmac.compare_digest(signature, _session_signature(secret, f"{user}|{expires_raw}"))


class AlphaGate:
    """ASGI middleware implementing the public-alpha access policy."""

    def __init__(self, app: Callable, *, username: str, password_hash: str,
                 trust_proxy: bool = False, limiter: FailureLimiter | None = None,
                 secure_transport: bool = True, session_secret: bytes | None = None,
                 trust_loopback: bool = False, public_entry: bool = False,
                 auth_required: bool = True, public_per_minute: int = 90) -> None:
        if not username or not password_hash:
            raise ValueError("the alpha gate requires a username and a password hash")
        self.app = app
        self.username = username
        self.password_hash = password_hash
        self.trust_proxy = bool(trust_proxy)
        self.limiter = limiter or FailureLimiter()
        self.secure_transport = bool(secure_transport)
        # An explicit secret survives restarts (deployments) so browsers are not logged out;
        # without one the credential hash is still a secret, but sessions end at every restart.
        self.session_secret = session_secret or password_hash.encode("utf-8")
        # Round 165: a switch to let a loopback client skip the credential prompt, so an operator testing over an SSH tunnel is not asked
        # for the password on every visit.
        #
        # **It is refused in public mode, and that guard is the whole point.** Measured the first time this shipped: the relay terminates
        # the tunnel and connects from 127.0.0.1, so on this deployment *every* public request arrives from loopback - the flag turned
        # anonymous access on for the entire internet, and curl without credentials returned 200. `MEDRADAR_PUBLIC_ALPHA=1` is what says
        # "this listener is the public entry", so the flag is ignored whenever it is set.
        self.trust_loopback = trust_loopback and not public_entry
        # Round 169, by the operator's instruction: the credential prompt on the public entry was more friction than the data justified.
        # Turning the gate off entirely would expose the workbench API and every non-Radar route, so what this switch removes is **only the
        # credentials**: the route allowlist and the read-only method rule stay, and the gate advertises the open state in a response header
        # so a reader can see it without reading this file.
        self.auth_required = auth_required
        # Only meaningful while the entry is anonymous; with credentials on, each request already costs a session check.
        self.request_limiter = RequestLimiter(public_per_minute,
                                              exempt=("127.", "::1", "[::1]", "localhost"))

    async def __call__(self, scope: dict[str, Any], receive: Callable, send: Callable) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path") or "/")
        method = str(scope.get("method") or "GET").upper()
        address = _client_address(scope, trust_proxy=self.trust_proxy)
        # ---------------------------------------------------------------- crawlers
        # Round 130（硬化工期 2/30）：爬虫不是读者。
        # 实测 2026-12-07：24 小时内 **14,771 次 `/download`** 全部来自同一个 GPTBot UA，单次最长 30 秒；
        # 当时 `/robots.txt` 返回 404，没有任何东西告诉它停。每一次导出都占着一个工作线程，而这台机器的 web 进程
        # 稳态就要 0.49 核（配额 0.60），于是 `/healthz` 连续超时 → watchdog 重启 → 读者拿到 502。
        # 两件事一起做：给合规爬虫一份 robots.txt，并且**不依赖它守规矩**——导出接口直接对爬虫 UA 说不。
        if path == "/robots.txt":
            await self._plain(send, 200, ROBOTS_TXT, scope,
                              extra_headers=((b"content-type", b"text/plain; charset=utf-8"),
                                             (b"cache-control", b"public, max-age=3600")))
            return
        if path == "/sitemap.xml":
            host = ""
            for hk, hv in (scope.get("headers") or []):
                if bytes(hk).lower() == b"host":
                    host = bytes(hv).decode("latin-1", "ignore")
                    break
            base = "https://" + (host if host and all(c.isalnum() or c in ".-:" for c in host) else "medradar.icu")
            await self._plain(send, 200, build_sitemap_xml(base), scope,
                              extra_headers=((b"content-type", b"application/xml; charset=utf-8"),
                                             (b"cache-control", b"public, max-age=3600")))
            return
        if path.startswith("/download") and _crawler_name(scope):
            LOGGER.info("export refused to a crawler address=%s ua=%s", address, _user_agent(scope)[:60])
            await self._plain(send, 403, EXPORT_REFUSED, scope,
                              extra_headers=((b"content-type", b"text/plain; charset=utf-8"),
                                             (b"cache-control", b"no-store")))
            return


        if path in OPEN_PATHS:
            if method not in SAFE_METHODS:
                await self._plain(send, 405, b"Method Not Allowed\n", scope,
                                  extra_headers=((b"allow", b"GET, HEAD"),))
                return
            await self.app(scope, receive, self._secured(send, scope))
            return

        if not path_allowed(path):
            redirect = legacy_redirect_target(path)
            if redirect and method in SAFE_METHODS:
                await self._plain(send, 302, b"", scope,
                                  extra_headers=((b"location", redirect.encode("latin-1")),))
                return
            accept = ""
            for header_name, header_value in (scope.get("headers") or []):
                if bytes(header_name).lower() == b"accept":
                    accept = bytes(header_value).decode("latin-1", "ignore")
                    break
            if method in SAFE_METHODS and "text/html" in accept and not path.startswith("/api/"):
                try:
                    from .pages import not_found_page
                    payload = not_found_page(path).encode("utf-8")
                    await self._plain(send, 404, payload, scope,
                                      extra_headers=((b"content-type", b"text/html; charset=utf-8"),
                                                     (b"cache-control", b"no-store")))
                    return
                except Exception as error:  # noqa: BLE001 - a 404 page must never become a 500
                    LOGGER.warning("branded 404 failed path=%s error=%s", path, error)
            await self._plain(send, 404, b"Not Found\n", scope)
            return
        self_authenticated_post = method == "POST" and path in SELF_AUTHENTICATED_POSTS
        if self_authenticated_post:
            # The beacon endpoint itself requires X-Medradar-Beacon == the shared
            # secret (503 when unset, 403 when wrong). Do not require a human
            # Basic login for a machine observer, but keep one global rate gate.
            beacon_delay = self.request_limiter.check(address)
            if beacon_delay > 0:
                LOGGER.warning("public entry rate limited address=%s path=%s retry_after=%.0fs",
                               address, path, beacon_delay)
                await self._plain(send, 429, b"Too Many Requests\n", scope,
                                  extra_headers=((b"retry-after", str(int(beacon_delay) + 1).encode()),))
                return
            await self.app(scope, receive, self._secured(send, scope))
            return
        if method not in SAFE_METHODS:
            await self._plain(send, 405, b"Method Not Allowed\n", scope,
                              extra_headers=((b"allow", b"GET, HEAD"),))
            return

        remaining = self.limiter.locked(address)
        if remaining > 0:
            LOGGER.warning("alpha auth locked out address=%s path=%s retry_after=%ss",
                           address, path, remaining)
            await self._plain(
                send, 429, b"Too Many Attempts\n", scope,
                extra_headers=((b"retry-after", str(int(remaining)).encode()),),
            )
            return

        if not self.auth_required:
            wait = self.request_limiter.check(address)
            if wait > 0:
                LOGGER.warning("public entry rate limited address=%s path=%s retry_after=%.0fs",
                               address, path, wait)
                await self._plain(
                    send, 429, b"Too Many Requests\n", scope,
                    extra_headers=((b"retry-after", str(int(wait) + 1).encode()),),
                )
                return
            await self.app(scope, receive, self._secured(send, scope))
            return

        if self.trust_loopback and address in ("127.0.0.1", "::1", "localhost"):
            LOGGER.info("alpha loopback bypass path=%s", path)
            await self.app(scope, receive, self._secured(send, scope))
            return

        cookies = _cookies(scope)
        if session_valid(self.session_secret, cookies.get(_SESSION_COOKIE), self.username):
            await self.app(scope, receive, self._secured(send, scope))
            return

        credentials = _basic_credentials(scope)
        valid = False
        if credentials and hmac.compare_digest(str(credentials[0]), self.username):
            # PBKDF2 is CPU-bound: keep it off the event loop. Blocking here stalled every
            # concurrent request (including /healthz) behind ~100 ms of hashing per call.
            loop = asyncio.get_running_loop()
            valid = await loop.run_in_executor(
                None, verify_password, credentials[1], self.password_hash
            )
        if not valid:
            triggered = self.limiter.record_failure(address)
            LOGGER.warning("alpha auth failure address=%s path=%s method=%s lockout=%s",
                           address, path, method, triggered)
            await self._unauthorized(send, scope)
            return

        self.limiter.record_success(address)
        token = issue_session(self.session_secret, self.username)
        await self.app(scope, receive, self._secured(send, scope, session_token=token))

    # ------------------------------------------------------------------ responses
    def _secured(self, send: Callable, scope: dict[str, Any],
                 *, session_token: str | None = None) -> Callable:
        async def wrapped(message: dict[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                path = str(scope.get("path") or "/")
                headers = [(k, v) for k, v in (message.get("headers") or []) if k.lower() != b"cache-control"]
                headers.extend(SECURITY_HEADERS)
                headers.append((b"cache-control", cache_policy(path)))
                if self._is_https(scope):
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                headers.append((b"x-robots-tag", b"noindex, nofollow"))
                headers.append((b"x-medradar-auth",
                                b"off" if not self.auth_required else b"required"))
                if session_token:
                    cookie = (
                        f"{_SESSION_COOKIE}={session_token}; Path=/; HttpOnly; SameSite=Lax; "
                        f"Max-Age={_SESSION_MAX_AGE}"
                    )
                    if self._is_https(scope):
                        cookie += "; Secure"
                    headers.append((b"set-cookie", cookie.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        return wrapped

    def _is_https(self, scope: dict[str, Any]) -> bool:
        if scope.get("scheme") == "https":
            return True
        if not self.trust_proxy:
            return False
        for key, value in scope.get("headers") or []:
            if key.lower() == b"x-forwarded-proto":
                return value.decode("latin-1").split(",")[0].strip().lower() == "https"
        return False

    async def _unauthorized(self, send: Callable, scope: dict[str, Any]) -> None:
        await self._plain(
            send, 401, b"Authentication required\n", scope,
            extra_headers=((b"www-authenticate", f'Basic realm="{REALM}", charset="UTF-8"'.encode()),),
        )

    async def _plain(self, send: Callable, status: int, body: bytes, scope: dict[str, Any],
                     *, extra_headers: tuple[tuple[bytes, bytes], ...] = ()) -> None:
        headers = [
            (b"content-type", b"text/plain; charset=utf-8"),
            (b"content-length", str(len(body)).encode()),
            (b"x-robots-tag", b"noindex, nofollow"),
            *SECURITY_HEADERS,
            *extra_headers,
        ]
        # A caller may replace the default content-type (e.g. branded 404 HTML); keep exactly one.
        _ct = [(k, v) for k, v in headers if k.lower() == b"content-type"]
        if len(_ct) > 1:
            headers = [(k, v) for k, v in headers if k.lower() != b"content-type"] + [_ct[-1]]
        if self._is_https(scope):
            headers.append((b"strict-transport-security", b"max-age=31536000"))
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})


def install_alpha_gate(app: Callable) -> Callable:
    """Wrap ``app`` when the environment enables the gate; otherwise return it unchanged.

    Fails closed: ``MEDRADAR_ALPHA_GATE=1`` with a missing or malformed hash raises at import,
    so a misconfigured deployment does not serve an unauthenticated database.
    """
    if os.environ.get("MEDRADAR_ALPHA_GATE") != "1":
        return app
    username = str(os.environ.get("MEDRADAR_ALPHA_USER") or "").strip()
    password_hash = str(os.environ.get("MEDRADAR_ALPHA_HASH") or "").strip()
    if not username or not password_hash:
        raise RuntimeError(
            "MEDRADAR_ALPHA_GATE=1 requires MEDRADAR_ALPHA_USER and MEDRADAR_ALPHA_HASH"
        )
    trust_proxy = os.environ.get("MEDRADAR_ALPHA_TRUST_PROXY") == "1"
    trust_loopback = os.environ.get("MEDRADAR_ALPHA_TRUST_LOOPBACK") == "1"
    secret_raw = str(os.environ.get("MEDRADAR_ALPHA_SESSION_SECRET") or "").strip()
    secret: bytes | None = None
    if secret_raw:
        try:
            secret = bytes.fromhex(secret_raw)
        except ValueError:
            secret = secret_raw.encode("utf-8")
        if len(secret) < 16:
            raise RuntimeError("MEDRADAR_ALPHA_SESSION_SECRET must be at least 16 bytes")
    LOGGER.info("public alpha gate enabled user=%s trust_proxy=%s session_secret=%s",
                username, trust_proxy, "configured" if secret else "derived")
    public_entry = os.environ.get("MEDRADAR_PUBLIC_ALPHA") == "1"
    auth_off = os.environ.get("MEDRADAR_ALPHA_AUTH", "on").strip().lower() in ("off", "0", "no", "none")
    try:
        per_minute = int(os.environ.get("MEDRADAR_ALPHA_PER_MINUTE") or 90)
    except ValueError:
        per_minute = 90
    if auth_off:
        LOGGER.warning("public alpha credentials are OFF by operator choice: the route allowlist and the "
                       "read-only rule still apply, but every allowed GET is anonymous")
    if trust_loopback and public_entry:
        LOGGER.warning("MEDRADAR_ALPHA_TRUST_LOOPBACK ignored: this is the public entry, and the relay "
                       "connects from loopback - the bypass would apply to every anonymous visitor")
    return AlphaGate(app, username=username, password_hash=password_hash,
                     trust_proxy=trust_proxy, session_secret=secret,
                     trust_loopback=trust_loopback, public_entry=public_entry,
                     auth_required=not auth_off, public_per_minute=per_minute)


def install_export_budget(app: Callable) -> Callable:
    """把导出接口串行化。**在最外层包**，所以连鉴权与限流之前就生效。

    硬化工期第 3 轮（H-12）实测：一个 device 导出自带 6.9–9.7 秒，单独跑时 `/healthz` 仍 0.03 秒——导出本身没堵事件循环；
    把站点拖垮的是**堆积**（爬虫同时拉十几条，排在后面的变成 35 秒、90 秒，直到连接被砍、读者看到 502）。
    一次只放一个导出，其余立刻 429 + Retry-After：这是诚实，不是限速噱头。页面、`/healthz`、API 完全不经过它。
    """
    return ExportBudget(app)



def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Generate a MedRadar alpha password hash.")
    parser.add_argument("--hash", dest="password", required=True,
                        help="plaintext password to hash (it is not written anywhere)")
    args = parser.parse_args(argv)
    print(hash_password(args.password))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


