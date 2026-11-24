"""ASGI entrypoint for uvicorn."""

from asgiref.wsgi import WsgiToAsgi

from stars import create_app

app = WsgiToAsgi(create_app())
