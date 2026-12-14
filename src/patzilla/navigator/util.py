# -*- coding: utf-8 -*-
# (c) 2013-2016 Andreas Motl, Elmyra UG
import traceback
import collections
from typing import Dict

from patzilla.access.generic.exceptions import ServiceError


def get_exception_message(ex, add_traceback=False):
    name = ex.__class__.__name__
    description = '%s: %s' % (name, str(ex.message))
    if add_traceback:
        description += '\n' + get_safe_traceback(ex)
    return description

def get_safe_traceback(ex):
    if not isinstance(ex, ServiceError):
        tb = traceback.format_exc()
        return tb
    else:
        return 'traceback not displayed for service errors'

def safe_value(value):
    """
    Gracefully convert a dict-like object to a vanilla dict,
    e.g. CaseInsensitiveDict to dict
    """
    if hasattr(value, 'items') and callable(value.items):
        return dict(list(value.items()))
    else:
        return value

def headers_to_dict(headers):
    """
    Convert an HTTP header mapping to a plain dict with lowercase names.

    HTTP header names are case-insensitive. Flattening requests'
    `CaseInsensitiveDict` into a plain dict would otherwise lose that property,
    so normalize names for stable JSON Pointer lookups like `headers/content-type`.
    """
    return dict((str(name).lower(), value) for name, value in headers.items())

def dict_subset(bigdict, *wanted_keys):
    #return dict([(i, safe_value(bigdict[i])) for i in wanted_keys if i in bigdict])
    return dict([(i, safe_value(bigdict[i])) for i in wanted_keys])

def dict_prefix_key(d, prefix):
    # prefix keys in dictionary
    new = {}
    for key, value in d.items():
        key = prefix + key
        new[key] = value
    return new

def object_attributes_to_dict(obj, attribute_names):
    return dict([(attr, safe_value(getattr(obj, attr))) for attr in attribute_names if hasattr(obj, attr)])

# https://gist.github.com/angstwad/bf22d1822c38a92ec0a9
def dict_merge(dct, merge_dct):
    """ Recursive dict merge. Inspired by :meth:``dict.update()``, instead of
    updating only top-level keys, dict_merge recurses down into dicts nested
    to an arbitrary depth, updating keys. The ``merge_dct`` is merged into
    ``dct``.
    :param dct: dict onto which the merge is executed
    :param merge_dct: dct merged into dct
    :return: None
    """
    for k, v in merge_dct.items():
        if (k in dct and isinstance(dct[k], dict)
            and isinstance(merge_dct[k], Dict)):
            dict_merge(dct[k], merge_dct[k])
        else:
            dct[k] = merge_dct[k]
