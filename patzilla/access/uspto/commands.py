# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
About
=====
Run requests to the USPTO Open Data Portal from the command line.

Synopsis
========
Direct mode, without configuration file::

    export USPTO_API_KEY=...
    patzilla uspto search "applicationNumberText:18045436"
    patzilla uspto document US11646472

Use configuration file::

    export PATZILLA_CONFIG=patzilla/config/development-local.ini
    patzilla uspto search "applicationMetaData.inventorBag.inventorNameText:Smith"
"""
import logging

import click

from patzilla.boot.config import BootConfiguration
from patzilla.boot.framework import setup_environment
from patzilla.util.config import get_configfile_from_commandline
from patzilla.util.data.container import SmartMunch, jd

logger = logging.getLogger(__name__)


@click.group(name="uspto")
@click.pass_context
def uspto_cli(ctx):
    """
    Access the USPTO Open Data Portal data source adapter.
    """
    env = setup_environment(
        configfile=get_configfile_from_commandline(),
        bootconfiguration=BootConfiguration(datasources=["uspto"]),
    )
    ctx.meta["app_env"] = env


@click.command(name="search")
@click.argument("expression", type=str, required=True)
@click.option("--limit", type=int, default=25, required=False, help="Number of results to return.")
@click.pass_context
def search(ctx, expression, limit):
    """
    Search the USPTO Open Data Portal Patent Data API.

    The `expression` argument accepts Lucene Query Syntax. See also
    https://lucene.apache.org/core/9_4_2/queryparser/org/apache/lucene/queryparser/classic/package-summary.html
    """
    client = ctx.find_root().meta["app_env"]["state"].client("uspto")
    if client is None:
        raise click.ClickException("USPTO ODP: Data source not configured. Set USPTO_API_KEY.")

    results = client.search(SmartMunch({"expression": expression}), SmartMunch({"offset": 0, "limit": limit}))
    print(jd(results))


@click.command(name="document")
@click.argument("document_number", type=str, required=True)
@click.pass_context
def document(ctx, document_number):
    """
    Look up bibliographic data for a US patent, publication, or application.
    """
    client = ctx.find_root().meta["app_env"]["state"].client("uspto")
    if client is None:
        raise click.ClickException("USPTO ODP: Data source not configured. Set USPTO_API_KEY.")

    try:
        result = client.get_document(document_number)
    except ValueError as ex:
        raise click.ClickException(str(ex))
    if result is None:
        raise click.ClickException("USPTO ODP: Document not found: {}".format(document_number))
    print(jd(result))


uspto_cli.add_command(cmd=search)
uspto_cli.add_command(cmd=document)
