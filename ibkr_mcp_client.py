"""Official MCP SDK transport for IBKR; only allowlisted market-data tools allowed.

The ChatGPT connection cannot be exported to this process. Authorize this
client separately with --authorize; subsequent runs reuse/refresh its private
OAuth state. Never ask the owner to paste session tokens into chat or GitHub.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
from urllib.parse import parse_qs, urlparse

from ibkr_mcp import ENDPOINT, READ_TOOLS, SOURCE, collect_spx

CALLBACK = "http://127.0.0.1:8765/callback"
CLIENT_URI = "https://github.com/SuhailAlyami/market-signal-bot-"
USER_AGENT = "SuhailHunter/1.0 (+https://github.com/SuhailAlyami/market-signal-bot-)"


def add_ibkr_identity_headers(request):
    """Identify this client honestly on every IBKR HTTP request.

    The MCP SDK constructs OAuth discovery/registration/token requests itself;
    httpx client-level headers do not reach those auth-flow requests.  IBKR's
    edge returned 403 for those anonymous requests, while the same standard
    dynamic-registration payload succeeded with this explicit identity.
    This is not browser impersonation: the name and repository are ours.
    """
    if request.url.scheme == "https" and request.url.host == "api.ibkr.com":
        request.headers["User-Agent"] = USER_AGENT
        request.headers.setdefault("Accept", "application/json")
    return request


async def ibkr_identity_request_hook(request):
    """httpx request hook; also runs for SDK-generated OAuth requests."""
    add_ibkr_identity_headers(request)


class AuthorizationRequired(Exception):
    pass


def _windows_user_sid():
    import win32api
    import win32con
    import win32security

    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    try:
        return win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    finally:
        token.Close()


def _protect_oauth_path(path, *, directory=False):
    """Use a protected current-user DACL on Windows, owner-only modes on POSIX."""
    if path.is_symlink():
        raise ValueError('OAuth storage must not be a symlink')
    if os.name != 'nt':
        os.chmod(path, 0o700 if directory else 0o600)
        return
    # pywin32 is installed by the MCP SDK on Windows. Missing ACL support must
    # fail closed; Windows chmod only changes the read-only attribute.
    import ntsecuritycon
    import win32security

    acl = win32security.ACL()
    flags = (win32security.OBJECT_INHERIT_ACE | win32security.CONTAINER_INHERIT_ACE) if directory else 0
    acl.AddAccessAllowedAceEx(win32security.ACL_REVISION, flags,
                            ntsecuritycon.FILE_ALL_ACCESS, _windows_user_sid())
    win32security.SetNamedSecurityInfo(
        str(path), win32security.SE_FILE_OBJECT,
        win32security.DACL_SECURITY_INFORMATION | win32security.PROTECTED_DACL_SECURITY_INFORMATION,
        None, None, acl, None)


def _oauth_path_is_private(path):
    if path.is_symlink():
        return False
    if os.name != 'nt':
        return not path.stat().st_mode & 0o077
    import ntsecuritycon
    import win32security

    descriptor = win32security.GetNamedSecurityInfo(
        str(path), win32security.SE_FILE_OBJECT, win32security.DACL_SECURITY_INFORMATION)
    acl = descriptor.GetSecurityDescriptorDacl()
    if acl is None or acl.GetAceCount() != 1:
        return False
    kind, mask, sid = acl.GetAce(0)
    return (bool(descriptor.GetSecurityDescriptorControl()[0] & win32security.SE_DACL_PROTECTED)
            and kind[0] == win32security.ACCESS_ALLOWED_ACE_TYPE
            and mask == ntsecuritycon.FILE_ALL_ACCESS and sid == _windows_user_sid())


class PrivateOAuthStorage:
    """Persist only on an operator-controlled filesystem outside the checkout."""
    def __init__(self, directory=None):
        self.directory = Path(directory or os.getenv(
            "IBKR_MCP_AUTH_DIR", str(Path.home() / ".local/share/suhail-hunter/ibkr"))).expanduser().resolve()
        root = Path(__file__).resolve().parent
        if self.directory == root or root in self.directory.parents:
            raise ValueError("OAuth storage must be outside the repository")

    def _read(self, name):
        path = self.directory / name
        if not path.exists():
            return None
        if not _oauth_path_is_private(path):
            raise ValueError("OAuth files must be private to the current user (POSIX 0600 or Windows DACL)")
        return json.loads(path.read_text())

    def _write(self, name, value):
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        _protect_oauth_path(self.directory, directory=True)
        fd, temporary = tempfile.mkstemp(dir=self.directory, prefix=".oauth-")
        try:
            with os.fdopen(fd, "w") as stream:
                _protect_oauth_path(Path(temporary))
                json.dump(value.model_dump(mode="json"), stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.directory / name)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    async def get_tokens(self):
        from mcp.shared.auth import OAuthToken
        value = self._read("tokens.json")
        tokens = OAuthToken.model_validate(value) if value is not None else None
        if tokens and tokens.scope and set(tokens.scope.split()) - {"mcp.read"}:
            raise ValueError("Broader OAuth scope denied")
        return tokens

    async def set_tokens(self, tokens):
        if tokens.scope and set(tokens.scope.split()) - {"mcp.read"}:
            raise ValueError("Broader OAuth scope denied")
        self._write("tokens.json", tokens)

    async def get_client_info(self):
        from mcp.shared.auth import OAuthClientInformationFull
        value = self._read("client.json")
        return OAuthClientInformationFull.model_validate(value) if value is not None else None

    async def set_client_info(self, client_info):
        self._write("client.json", client_info)


class LoopbackCallback:
    """Local callback only; query strings and authorization codes are never logged."""
    def __init__(self):
        self.result = None
        self.event = threading.Event()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                parsed = urlparse(self.path)
                if parsed.path != "/callback" or self.headers.get("Host") != "127.0.0.1:8765":
                    self.send_error(404)
                    return
                values = parse_qs(parsed.query)
                if len(values.get("code", [])) != 1 or len(values.get("state", [])) != 1:
                    self.send_error(400)
                    return
                owner.result = (values["code"][0], values["state"][0])
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(b"Authorization received. Return to Suhail Hunter.")
                owner.event.set()

        self.server = HTTPServer(("127.0.0.1", 8765), Handler)

    async def wait(self):
        if not await asyncio.to_thread(self.event.wait, 180):
            raise AuthorizationRequired("Authorization timed out")
        return self.result

    def start(self):
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class ReadOnlyTools:
    """Discover exact server names, validate schemas, reject every other tool."""
    def __init__(self, session, descriptions):
        self.session = session
        self.tools = {}
        for short in READ_TOOLS:
            matches = [tool for tool in descriptions if tool.name == short
                       or tool.name.endswith("_" + short)]
            if len(matches) != 1:
                raise ValueError("Missing or ambiguous read-only tool: " + short)
            self.tools[short] = matches[0]

    async def __call__(self, name, arguments):
        if name not in READ_TOOLS:
            raise PermissionError("Only read-only market-data tools are allowed")
        from jsonschema import validate
        tool = self.tools[name]
        validate(arguments, tool.inputSchema)
        return await self.session.call_tool(tool.name, arguments=arguments)


def oauth_provider(storage, redirect, receive, callback_url=CALLBACK):
    from mcp.client.auth import OAuthClientProvider
    from mcp.shared.auth import OAuthClientMetadata
    from pydantic import AnyUrl, ConfigDict, field_validator

    class ReadOnlyMetadata(OAuthClientMetadata):
        # SDK scope discovery otherwise replaces the requested scope with ALL
        # scopes advertised by a resource, including trading scopes. Constrain
        # assignment as well as construction; never authorize those scopes.
        model_config = ConfigDict(validate_assignment=True)

        @field_validator("scope", mode="before")
        @classmethod
        def keep_read_only(cls, value):
            return "mcp.read"

    return OAuthClientProvider(
        server_url=ENDPOINT,
        client_metadata=ReadOnlyMetadata(
            client_name="Suhail Hunter market-data reader", client_uri=AnyUrl(CLIENT_URI),
            software_id="suhail-hunter-market-data-reader", software_version="1.0",
            redirect_uris=[AnyUrl(callback_url)],
            grant_types=["authorization_code", "refresh_token"], response_types=["code"],
            token_endpoint_auth_method="none", scope="mcp.read"),
        storage=storage, redirect_handler=redirect, callback_handler=receive)


async def run_collection(*, authorize=False, storage=None, history_sink=None, collector=None,
                         web_authorization=None):
    """No implicit sign-in in a scheduled job; auth failures are observable."""
    base = {"schema_version": 1, "source": SOURCE, "orders_enabled": False,
            "readiness": "NOT_READY", "contracts": [], "candidates": {},
            "observed_at": datetime.now(timezone.utc).isoformat()}
    callback = None
    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
        import httpx

        storage = storage or PrivateOAuthStorage()
        if not authorize and (await storage.get_tokens() is None or await storage.get_client_info() is None):
            return {**base, "status": "authorization_required", "reason": "authorize_runtime_separately"}
        if authorize and web_authorization is None:
            callback = LoopbackCallback()
            callback.start()

        async def redirect(url):
            if not authorize:
                raise AuthorizationRequired()
            parsed = urlparse(url)
            if parsed.scheme != "https" or parsed.hostname != "api.ibkr.com":
                raise ValueError("Unexpected authorization host")
            if web_authorization is not None:
                web_authorization.set_redirect(url)
            else:
                print("Open this IBKR authorization link on this machine (do not paste credentials into chat):")
                print(url)

        async def receive():
            if web_authorization is not None:
                return await web_authorization.wait()
            if callback is None:
                raise AuthorizationRequired()
            return await callback.wait()

        oauth = oauth_provider(storage, redirect, receive,
                              web_authorization.callback_url if web_authorization else CALLBACK)
        async with httpx.AsyncClient(auth=oauth, timeout=30, follow_redirects=False,
                                  headers={"User-Agent": USER_AGENT},
                                  event_hooks={"request": [ibkr_identity_request_hook]}) as http:
            async with streamable_http_client(ENDPOINT, http_client=http) as transport:
                async with ClientSession(transport[0], transport[1]) as session:
                    await session.initialize()
                    listing = await session.list_tools()
                    tools = ReadOnlyTools(session, listing.tools)
                    return await collector(tools) if collector else await collect_spx(tools, history_sink=history_sink)
    except ImportError:
        return {**base, "status": "setup_required", "reason": "install_requirements_ibkr"}
    except AuthorizationRequired:
        return {**base, "status": "authorization_required", "reason": "renew_runtime_authorization"}
    except Exception as exc:
        from ibkr_market_data import IBKRDataUnavailable
        if isinstance(exc, IBKRDataUnavailable):
            return {**base, "status": "data_unavailable", "reason": exc.reason,
                    "error_type": type(exc).__name__}
        return {**base, "status": "error", "reason": "mcp_connection_failed",
                "error_type": type(exc).__name__}
    finally:
        if callback is not None:
            callback.close()

