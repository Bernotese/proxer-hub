import pytest


@pytest.fixture(autouse=True)
def no_service_checks(monkeypatch):
    """The other tests run steps against a stand-in where no service listens: do not wait for its answers.
    test_service_checks.py covers the checks themselves."""
    monkeypatch.setattr("proxer.engine.modules._service_checks", lambda *a, **kw: None)
