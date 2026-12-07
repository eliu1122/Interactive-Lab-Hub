#!/bin/sh
# systemd starts in this directory. The secret can be entered after boot.
set -eu
cd "$(dirname "$0")"
if ! .venv/bin/python -c 'from link import load_config; raise SystemExit(not bool(load_config().get("secret")))'; then
    echo 'Waiting for the shared Lit Windows secret (--set-secret).'
    until .venv/bin/python -c 'from link import load_config; raise SystemExit(not bool(load_config().get("secret")))'; do sleep 3; done
fi
exec .venv/bin/python -u lit_windows.py
