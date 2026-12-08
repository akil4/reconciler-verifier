from entity_reconciler import __version__


def test_reconciler_package_imports() -> None:
    assert __version__ == "0.1.0"
