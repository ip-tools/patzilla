# -*- coding: utf-8 -*-
# (c) 2013-2026 Andreas Motl, Elmyra UG
"""
Deployment tasks for PatZilla installations.

Ported from Fabric 1 to Invoke, which supports Python 3.

Because the collection is named `fabfile.py`, invoke it using:

    inv -c fabfile --list
    inv -c fabfile install --target=develop

Invoke runs commands on the local machine only, so the tasks wrap `ssh`,
`scp`, and `rsync` to reach the installation host configured by the
`PATZILLA_HOST` environment variable.
"""
import os
import posixpath
import shlex

from invoke import task

INSTALLATION_HOST = os.environ.get("PATZILLA_HOST", "localhost")
INSTALLATION_PATH = "/opt/patzilla"


def remote_run(command: str) -> str:
    """Wrap a command for execution on the installation host."""
    return f"ssh {shlex.quote(INSTALLATION_HOST)} {shlex.quote(command)}"


def remote_copy(local_path: str, target_path: str) -> str:
    """Wrap `scp` for uploading a file to the installation host."""
    return f"scp {shlex.quote(local_path)} {shlex.quote(INSTALLATION_HOST + ':' + target_path)}"


@task
def install(c, version="", target=""):
    """Install a PatZilla package release into a target environment."""
    if not target:
        raise SystemExit('Task argument "target" is required.')

    project_path = os.path.dirname(os.path.abspath(__file__))
    if not version:
        version = get_project_version(project_path)

    pkg_name = get_project_name()
    print(f"Installing package {pkg_name}, version {version} to target {target}.")

    target_path = os.path.join(INSTALLATION_PATH, "sites", target)
    # Existing hosts may still point uWSGI at `.venv2`; update the service configuration.
    venv_path = os.path.join(target_path, ".venv")
    pip_path = posixpath.join(venv_path, "bin", "pip")

    # Create the target directory and virtual environment when missing.
    c.run(remote_run(f"mkdir --parents {shlex.quote(target_path)}"))
    c.run(remote_run(f"test -d {shlex.quote(venv_path)} || python3 -m venv {shlex.quote(venv_path)}"))

    setup_package(c, f"{pkg_name}=={version}", pip_path)
    upload_config(c, "./src/patzilla/config/production.ini.tpl", target_path)
    restart_service(c, target)


def setup_package(c, package, pip_path, options=""):
    """Install or upgrade a package using the target environment's pip."""
    c.run(remote_run(f"{shlex.quote(pip_path)} install --upgrade pip setuptools wheel"))
    c.run(remote_run(f"{shlex.quote(pip_path)} install --verbose {options} {shlex.quote(package)}"))


def upload_config(c, config_path, target_path):
    """Upload the configuration file blueprint to the target environment."""
    c.run(remote_copy(config_path, posixpath.join(target_path, posixpath.basename(config_path))))


def restart_service(c, target):
    """Reload the uWSGI application for the target environment."""
    uwsgi_names = {
        "develop": "patentsearch-develop",
        "staging": "patentsearch-staging",
        "prod": "patentsearch-prod",
        "patoffice": "patentsearch.patoffice",
        "vdpm": "patentsearch.vdpm",
    }
    uwsgi_name = uwsgi_names.get(target, target)
    if uwsgi_name:
        c.run(remote_run(f"service uwsgi reload {shlex.quote(uwsgi_name)}"))
    else:
        print(f'WARNING: Could not restart service "{target}"')


@task
def upload_nginx_auth(c):
    """Upload the `nginx-auth` directory to the installation host."""
    source = "nginx-auth/"
    target = posixpath.join(INSTALLATION_PATH, "nginx-auth") + "/"
    c.run(f"rsync --archive --compress --verbose {shlex.quote(source)} {shlex.quote(INSTALLATION_HOST + ':' + target)}")


def get_project_version(project_path):
    """Derive the project version from the Git tags."""
    from versioningit import get_version

    return get_version(project_path)


def get_project_name():
    """Return the distribution name of the project."""
    return "patzilla"
