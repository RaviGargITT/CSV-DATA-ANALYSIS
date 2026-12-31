import html
from pathlib import Path

from csv_analyzer.reporting.report_formatting import _display, _escape


def _write_charts(directory: Path, columns: list[dict[str, object]]) -> None:
    directory.mkdir()
    for index, column in enumerate(columns, start=1):
        if column.get("histogram"):
            svg = _histogram_svg(column)
        elif column["inferred_type"] in {"categorical", "text", "boolean"}:
            svg = _frequency_svg(column)
        else:
            continue
        (directory / f"column-{index:03d}.svg").write_text(svg, encoding="utf-8")



def _frequency_svg(column: dict[str, object]) -> str:
    values = column["frequencies"][:10]
    max_count = max((item["count"] for item in values), default=1)
    svg_rows = []
    for index, item in enumerate(values):
        y = 28 + index * 30
        width = 300 * item["count"] / max_count
        label = html.escape(str(item["value"])[:42], quote=True)
        svg_rows.append(
            f'<text x="8" y="{y + 14}" font-size="12">{label}</text>'
            f'<rect x="320" y="{y}" width="{width:.2f}" height="18" fill="#176b87"/>'
            f'<text x="{325 + width:.2f}" y="{y + 14}" font-size="12">{item["count"]}</text>'
        )
    height = max(50, 38 + len(values) * 30)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label="{_escape(column["name"])} value frequencies" '
        f'viewBox="0 0 680 {height}" width="680" height="{height}">'
        + "".join(svg_rows)
        + "</svg>"
    )



def _histogram_svg(column: dict[str, object]) -> str:
    bins = column["histogram"]
    maximum_count = max((item["count"] for item in bins), default=1)
    bars = []
    for index, item in enumerate(bins):
        bar_height = 130 * item["count"] / maximum_count if maximum_count else 0
        x = 48 + index * 48
        y = 155 - bar_height
        bars.append(
            f'<rect x="{x}" y="{y:.2f}" width="38" height="{bar_height:.2f}" fill="#176b87"/>'
            f'<text x="{x}" y="174" font-size="9" transform="rotate(35 {x} 174)">'
            f'{_escape(_display(item["lower"]))}</text>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label="{_escape(column["name"])} numeric distribution" '
        'viewBox="0 0 560 220" width="560" height="220">'
        '<line x1="42" y1="155" x2="540" y2="155" stroke="#526273"/>'
        + "".join(bars)
        + "</svg>"
    )

