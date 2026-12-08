from claim_verifier import __version__


def test_verifier_package_imports() -> None:
    assert __version__ == "0.1.0"
