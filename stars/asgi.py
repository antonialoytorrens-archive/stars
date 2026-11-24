"""ASGI entrypoint for uvicorn (lazy app so import does not require secrets)."""

from __future__ import annotations

from asgiref.wsgi import WsgiToAsgi


class _LazyASGI:
    def __init__(self) -> None:
        self._app = None

    def _ensure(self):
        if self._app is None:
            from stars import create_app

            self._app = WsgiToAsgi(create_app())
        return self._app

    async def __call__(self, scope, receive, send):
        app = self._ensure()
        return await app(scope, receive, send)


app = _LazyASGI()
