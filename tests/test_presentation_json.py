"""Slide JSON: the nodes a slide is about are wrapped in <mark>, key to end of value."""

from __future__ import annotations

from tutor_coach.app.presentation import _json


def test_marks_a_scalar_node_without_its_comma():
    html = str(_json({"a": 1, "b": 2}, hot=("a",)))
    assert "<mark><b>&#34;a&#34;</b>: 1</mark>," in html and html.count("<mark>") == 1


def test_marks_every_line_of_a_nested_node():
    html = str(_json({"a": {"x": 1, "y": {"z": 2}}, "b": 2}, hot=("a",)))
    assert html.count("<mark>") == 6          # a {, x, y {, z, }, }
    assert "<mark><b>&#34;b&#34;</b>" not in html


def test_marks_a_key_at_any_depth_and_nothing_by_default():
    assert "<mark><b>&#34;z&#34;</b>: 2</mark>" in str(_json({"a": {"y": {"z": 2}}}, hot=("z",)))
    assert "<mark>" not in str(_json({"a": 1}))
