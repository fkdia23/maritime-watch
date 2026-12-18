from maritime_watch.flags import eu_rules, flag


def test_flag_is_read_from_the_mmsi() -> None:
    assert flag(230123000) == {"mid": 230, "country": "Finlande", "eu": True}
    assert flag(636012345) == {"mid": 636, "country": "Libéria", "eu": False}
    assert flag(992301234)["mid"] is None   # aide à la navigation (99x) : pas un navire
    assert flag(12345)["mid"] is None


def test_eu_rules_depend_on_the_flag() -> None:
    assert "liste européenne" in eu_rules(True)[0]
    assert any("escale" in r for r in eu_rules(False))
    assert "non identifié" in eu_rules(None)[0]
