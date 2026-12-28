import sys
from types import SimpleNamespace

from csv_analyzer.presentation.password_input import _read_windows_password


def test_windows_password_input_echoes_asterisks_and_supports_backspace(
    capsys,
    monkeypatch,
) -> None:
    characters = iter(("s", "e", "c", "r", "e", "t", "\b", "t", "\r"))
    monkeypatch.setitem(
        sys.modules,
        "msvcrt",
        SimpleNamespace(getwch=lambda: next(characters)),
    )

    password = _read_windows_password("Password: ")

    assert password == "secret"
    assert capsys.readouterr().out == "Password: ******\b \b*\n"
