# -*- coding: utf-8 -*-
# (c) 2017-2022 Andreas Motl <andreas.motl@ip-tools.org>
import sys
import logging


def boot_logging(options=None):
    log_level = logging.INFO
    if options and (options.get('--debug', False) or options.get('debug', False)):
        log_level = logging.DEBUG
    setup_logging(level=log_level)


def setup_logging(level=logging.INFO):
    #log_format = '%(asctime)-15s [%(name)-25s] %(levelname)-7s: %(message)s'
    log_format = '%(asctime)s %(levelname)-8.8s [%(name)-40s] %(message)s'
    logging.basicConfig(
        format=log_format,
        stream=sys.stderr,
        level=level)
    logging.getLogger("PIL").setLevel(logging.INFO)
    logging.getLogger("pymongo").setLevel(logging.INFO)
