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

echo "Verifying configuration-less startup"
python -c "
import os
os.environ.pop('PATZILLA_CONFIG', None)
from patzilla.web.settings import WebSettings
from patzilla.navigator.settings import GlobalSettings

settings = WebSettings.from_environment()
assert settings.configfile is None
assert settings.flavor == 'web'
global_settings = GlobalSettings()
assert global_settings.datasource_settings.datasources == ['ops', 'depatisnet']
print('Configuration-less defaults verified')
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

echo "Verifying PDF renderer"
python -c "
from patzilla.util.render.pdf import render_pdf

pdf = render_pdf('data:text/html,<h1>PatZilla</h1>')
assert pdf.startswith(b'%PDF'), pdf[:8]
print('PDF renderer produced', len(pdf), 'bytes')
"

echo "Self-test passed"
