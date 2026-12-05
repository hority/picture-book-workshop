#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
(cd client && npm ci && npm run build:prod)
if [ ! -e .env ]; then
  umask 077
  cp .env.example .env
fi
printf '%s\n' 'Set SECRET_KEY in src/.env, then run .venv/bin/python manage.py init-db.'
