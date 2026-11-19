"""Vercel entrypoint: every path is rewritten to this ASGI app."""

from app.main import app

__all__ = ["app"]
