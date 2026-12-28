"""Refuses very large requests before they are read."""
from starlette.responses import JSONResponse

MAX_JSON = 1 * 1024 * 1024
MAX_UPLOAD = 30 * 1024 * 1024


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        upload = headers.get(b"content-type", b"").startswith(b"multipart/form-data")
        limit = MAX_UPLOAD if upload else MAX_JSON
        length = headers.get(b"content-length", b"0")
        if b"transfer-encoding" in headers or not length.isdigit():
            refused = JSONResponse({"detail": "The request has no size."}, status_code=411)
            return await refused(scope, receive, send)
        if int(length) > limit:
            refused = JSONResponse(
                {"detail": f"Send at most {limit // (1024 * 1024)} MB at a time."},
                status_code=413)
            return await refused(scope, receive, send)
        await self.app(scope, receive, send)
