import html

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Table, TableStyle

_TABLE_HEAD = colors.HexColor("#18324b")
_TABLE_GRID = colors.HexColor("#d4dde6")


def _build_styles() -> dict[str, ParagraphStyle]:
    defaults = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "ReportTitle",
            parent=defaults["Title"],
            fontName="VeraBd",
            fontSize=22,
            leading=27,
            textColor=_TABLE_HEAD,
            alignment=TA_CENTER,
            spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "ReportSubtitle",
            parent=defaults["Normal"],
            fontName="Vera",
            fontSize=9,
            leading=13,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#536273"),
            spaceAfter=12,
        ),
        "heading": ParagraphStyle(
            "SectionHeading",
            parent=defaults["Heading1"],
            fontName="VeraBd",
            fontSize=15,
            leading=19,
            textColor=_TABLE_HEAD,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "column": ParagraphStyle(
            "ColumnHeading",
            parent=defaults["Heading2"],
            fontName="VeraBd",
            fontSize=11,
            leading=14,
            textColor=_TABLE_HEAD,
            spaceBefore=9,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "ReportBody",
            parent=defaults["BodyText"],
            fontName="Vera",
            fontSize=8.5,
            leading=12,
            spaceAfter=5,
        ),
        "bullet": ParagraphStyle(
            "ReportBullet",
            parent=defaults["BodyText"],
            fontName="Vera",
            fontSize=8.5,
            leading=12,
            leftIndent=12,
            firstLineIndent=-8,
            spaceAfter=4,
        ),
        "table": ParagraphStyle(
            "ReportTable",
            parent=defaults["BodyText"],
            fontName="Vera",
            fontSize=7.5,
            leading=10,
        ),
        "table_header": ParagraphStyle(
            "ReportTableHeader",
            parent=defaults["BodyText"],
            fontName="VeraBd",
            fontSize=7.5,
            leading=10,
            textColor=colors.white,
        ),
    }


def _table(
    rows: list[tuple[object, ...]],
    styles: dict[str, ParagraphStyle],
    widths: list[float],
) -> Table:
    data = [
        [
            _paragraph(_safe(value), styles["table_header"] if row_index == 0 else styles["table"])
            for value in row
        ]
        for row_index, row in enumerate(rows)
    ]
    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _TABLE_HEAD),
                ("GRID", (0, 0), (-1, -1), 0.35, _TABLE_GRID),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f9")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _bullets(items: list[str], styles: dict[str, ParagraphStyle]) -> list[Paragraph]:
    return [
        _paragraph(f"• {_safe(item)}", styles["bullet"])
        for item in items
    ]


def _paragraph(value: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(value, style)


def _safe(value: object) -> str:
    return html.escape(str(value)).replace("\n", "<br/>")


def _display_score(value: object) -> str:
    if value is None:
        return "Not available"
    if isinstance(value, (int, float)):
        return format(value, ",.4g")
    return str(value)


def _draw_page_footer(canvas: object, document: object) -> None:
    canvas.saveState()
    canvas.setFont("Vera", 8)
    canvas.setFillColor(colors.HexColor("#536273"))
    canvas.drawString(17 * mm, 10 * mm, "CSV Data Analysis Report")
    canvas.drawRightString(A4[0] - 17 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()
