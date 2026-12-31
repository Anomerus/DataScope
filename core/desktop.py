"""Only the private WebView profile receives the per-launch session cookie."""

from hmac import compare_digest

from starlette.requests import HTTPConnection
from starlette.responses import PlainTextResponse


class DesktopSession:
    def __init__(self, app, *, secret, port):
        self.app = app
        self.secret = secret.encode("ascii")
        self.host = f"127.0.0.1:{port}"

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            request = HTTPConnection(scope)
            value = request.cookies.get("datascope_session", "").encode()
            origin = request.headers.get("origin")
            if (
                request.headers.get("host") != self.host
                or (origin is not None and origin != "http://" + self.host)
                or not self.secret
                or not compare_digest(value, self.secret)
            ):
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                else:
                    await PlainTextResponse("Desktop session required.", 403)(
                        scope, receive, send
                    )
                return
        await self.app(scope, receive, send)
