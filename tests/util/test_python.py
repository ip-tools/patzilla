import re

import pytest

from patzilla.util.python import exception_traceback
from patzilla.util.python.decorators import memoize


def test_memoize():
    @memoize
    def something():
        return "foo"
    result = something()
    assert result == "foo"
    assert something.cache == {'(){}': 'foo'}


def test_exception_traceback(capsys):
    try:
        foobar  # ty: ignore[unresolved-reference]
    except NameError:
        output = exception_traceback()

    assert "Traceback (most recent call last)" in output
    assert "NameError: name \'foobar\' is not defined" in output
