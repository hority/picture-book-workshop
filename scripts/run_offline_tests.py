"""Run backend tests with disposable data and blocked Python network requests.

Usage: python scripts/run_offline_tests.py [pytest options/test paths]
Requires the application's dependencies and pytest. Does not load .env files.
"""

import os
from pathlib import Path
import socket
import secrets
import sys
import tempfile
from functools import partialmethod

import dotenv
import httpx
import pytest


def deny_network(*_args, **_kwargs):
    raise AssertionError("Network requests are disabled during offline tests")


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    args = [
        str(root / arg) if not arg.startswith('-') and (root / arg).exists() else arg
        for arg in sys.argv[1:]
    ] or ['-q', str(root / 'src/tests')]
    # Do not load production credentials or replace the disposable database.
    dotenv.load_dotenv = lambda *_args, **_kwargs: False
    socket.create_connection = deny_network
    socket.socket.connect = deny_network
    socket.socket.connect_ex = deny_network
    # Avoid optional host proxy dependencies; sockets remain blocked above.
    httpx.Client.__init__ = partialmethod(httpx.Client.__init__, trust_env=False)
    httpx.AsyncClient.__init__ = partialmethod(httpx.AsyncClient.__init__, trust_env=False)

    with tempfile.TemporaryDirectory(prefix="picturebook-offline-tests-") as temp:
        os.environ.update({
            "SECRET_KEY": secrets.token_urlsafe(48),
            "DATABASE_URL": f"sqlite:///{temp}/test.db",
            "CACHE_DIR": f"{temp}/cache", "VIDEOS_DIR": f"{temp}/videos",
            "OPENAI_API_KEY": "offline-test-key", "GROQ_API_KEY": "offline-test-key",
        })
        for name in ('CHAT_MODEL', 'IMAGE_MODEL', 'GPT_IMAGE_QUALITY', 'CUSTOM_TEXT', 'AI_CONFIG_PATH', 'PDF_FONT_PATH'):
            os.environ.pop(name, None)
        # Some legacy tests create relative files; contain those here as well.
        os.chdir(temp)
        try:
            return pytest.main(args)
        finally:
            os.chdir(root)


if __name__ == '__main__':
    raise SystemExit(main())
