#!/usr/bin/env bash

# Fail on error.
set -Eeuo pipefail

# Display all commands.
# set -x

echo "Invoking patzilla"
patzilla --version

echo "Generating configuration file"
configfile="$(mktemp)"
trap 'rm -f "$configfile"' EXIT
patzilla make-config production > "$configfile"

echo "Verifying built-in configuration"
python -c "
from patzilla.web.settings import WebSettings

settings = WebSettings.from_ini('/etc/patzilla/patzilla.ini')
assert settings.flavor == 'web'
assert settings.mongodb_uri is None
print('Configuration flavor:', settings.flavor)
"

echo "Loading application"
python -c "import patzilla.web.app"

echo "Verifying frontend bundles"
python -c "
from importlib.resources import files

bundle = files('patzilla.navigator') / 'static' / 'assets' / 'app-standalone.bundle.min.js'
assert bundle.is_file(), f'Missing frontend bundle: {bundle}'
print('Frontend bundle found:', bundle)
"

echo "Self-test passed"
