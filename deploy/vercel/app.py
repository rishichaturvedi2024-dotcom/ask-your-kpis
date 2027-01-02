"""The entry point Vercel looks for. build.sh puts the app itself beside this file."""

from backend.online import app

__all__ = ["app"]
