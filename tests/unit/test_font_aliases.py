"""Legacy Windows family names keep resolving, and only when they are unambiguous."""

from __future__ import annotations

from arcavex.services.text.service import _legacy_aliases


def test_a_dropped_weight_word_resolves_to_its_family() -> None:
    assert _legacy_aliases({"Archivo Black", "Inter"}) == {"Archivo": "Archivo Black"}


def test_a_real_family_of_that_name_wins() -> None:
    assert _legacy_aliases({"Archivo", "Archivo Black"}) == {}


def test_two_candidates_stay_unresolved() -> None:
    assert _legacy_aliases({"Archivo Black", "Archivo Light"}) == {}


def test_a_family_that_is_only_a_weight_word_or_has_none_is_left_alone() -> None:
    assert _legacy_aliases({"Black", "Schibsted Grotesk"}) == {}
