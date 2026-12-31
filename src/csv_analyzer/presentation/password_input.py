import getpass
import os
import sys


def read_password(prompt: str) -> str:
    if os.name == "nt" and sys.stdin.isatty():
        return _read_windows_password(prompt)
    return getpass.getpass(prompt)


def _read_windows_password(prompt: str) -> str:
    import msvcrt

    sys.stdout.write(prompt)
    sys.stdout.flush()
    characters: list[str] = []
    while True:
        character = msvcrt.getwch()
        if character in ("\r", "\n"):
            sys.stdout.write("\n")
            return "".join(characters)
        if character == "\x03":
            raise KeyboardInterrupt
        if character in ("\x00", "\xe0"):
            msvcrt.getwch()
            continue
        if character in ("\b", "\x7f"):
            if characters:
                characters.pop()
                sys.stdout.write("\b \b")
                sys.stdout.flush()
            continue
        if character.isprintable():
            characters.append(character)
            sys.stdout.write("*")
            sys.stdout.flush()
