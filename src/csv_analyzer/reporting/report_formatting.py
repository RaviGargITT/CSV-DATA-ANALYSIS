import html


def _display(value: object) -> str:
    return "Not available" if value is None else str(value)


def _escape(value: object) -> str:
    return html.escape(_display(value), quote=True)


def _markdown_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")
