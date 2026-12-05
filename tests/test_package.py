import resiroute


def test_version_is_semantic():
    parts = resiroute.__version__.split(".")
    assert len(parts) == 3
    assert all(p.isdigit() for p in parts)
