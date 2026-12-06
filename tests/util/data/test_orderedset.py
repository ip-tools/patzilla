# -*- coding: utf-8 -*-
import pytest

from patzilla.util.data.orderedset import OrderedSet


def test_ordered_set_basic_operations():
    empty = OrderedSet()
    assert len(empty) == 0
    assert list(empty) == []
    assert repr(empty) == "OrderedSet()"

    values = OrderedSet("abracadaba")
    assert list(values) == ["a", "b", "r", "c", "d"]
    assert len(values) == 5
    assert "a" in values
    assert "x" not in values
    assert repr(values) == "OrderedSet(['a', 'b', 'r', 'c', 'd'])"

    values.add("a")
    values.add("x")
    assert list(values) == ["a", "b", "r", "c", "d", "x"]

    values.discard("not-there")
    values.discard("b")
    assert list(values) == ["a", "r", "c", "d", "x"]


def test_ordered_set_reverse_and_pop():
    values = OrderedSet([1, 2, 3])
    assert list(reversed(values)) == [3, 2, 1]
    assert values.pop() == 3
    assert values.pop(last=False) == 1
    assert list(values) == [2]

    values.pop()
    with pytest.raises(KeyError, match="set is empty"):
        values.pop()


def test_ordered_set_equality():
    assert OrderedSet([1, 2, 3]) == OrderedSet([1, 2, 3])
    assert OrderedSet([1, 2, 3]) != OrderedSet([3, 2, 1])
    assert OrderedSet([1, 2, 3]) == {1, 2, 3}
    assert OrderedSet([1, 2, 3]) != {1, 2}
