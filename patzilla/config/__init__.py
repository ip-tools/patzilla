# -*- coding: utf-8 -*-
# (c) 2017 Andreas Motl <andreas@ip-tools.org>
from importlib.resources import files


def get_configuration(kind):
    configfile = '{kind}.ini.tpl'.format(kind=kind)
    return (files('patzilla.config') / configfile).read_text(encoding='utf-8')
