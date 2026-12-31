import pytest

from csv_analyzer.application.authentication import setup_initial_maintainer
from csv_analyzer.infrastructure.security_repository import SecurityRepository


TEST_PASSWORD = "correct horse battery staple"


@pytest.fixture(autouse=True)
def authenticated_cli(monkeypatch, tmp_path):
    monkeypatch.setattr("csv_analyzer.infrastructure.password_hasher._ITERATIONS", 10_000)
    database = tmp_path / "security.sqlite3"
    monkeypatch.setenv("CSV_ANALYZER_DB", str(database))
    repository = SecurityRepository(database)
    setup_initial_maintainer(repository, "test-maintainer", TEST_PASSWORD)
    monkeypatch.setattr("builtins.input", lambda prompt="": "test-maintainer")
    monkeypatch.setattr(
        "csv_analyzer.presentation.password_input.read_password",
        lambda prompt="": TEST_PASSWORD,
    )
