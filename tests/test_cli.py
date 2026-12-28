import sys

from ham_linux import cli, desktop


def test_no_arguments_open_desktop(monkeypatch):
    opened = []
    monkeypatch.setattr(sys, "argv", ["ham"])
    monkeypatch.setattr(desktop, "run", lambda: opened.append(True))

    cli.main()

    assert opened == [True]
