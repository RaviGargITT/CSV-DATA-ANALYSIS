from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, TTFError
from reportlab.platypus import SimpleDocTemplate
from reportlab.platypus.doctemplate import LayoutError

from csv_analyzer.reporting.dataset_report_errors import DatasetReportError
from csv_analyzer.reporting.dataset_report_pdf_layout import (
    _build_styles,
    _draw_page_footer,
)
from csv_analyzer.reporting.dataset_report_pdf_sections import _build_story


def write_pdf_report(path: Path, report: dict[str, object]) -> None:
    try:
        _register_fonts()
        styles = _build_styles()
        story = _build_story(report, styles)
        document = SimpleDocTemplate(
            str(path),
            pagesize=A4,
            rightMargin=17 * mm,
            leftMargin=17 * mm,
            topMargin=19 * mm,
            bottomMargin=18 * mm,
            title="CSV Data Analysis Report",
            author="CSV Data Analysis Platform",
        )
        document.build(
            story,
            onFirstPage=_draw_page_footer,
            onLaterPages=_draw_page_footer,
        )
    except (LayoutError, OSError, TTFError, TypeError, ValueError) as error:
        raise DatasetReportError(f"Could not create PDF report: {error}") from error


def _register_fonts() -> None:
    import reportlab

    fonts = Path(reportlab.__file__).parent / "fonts"
    for name, filename in (("Vera", "Vera.ttf"), ("VeraBd", "VeraBd.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(fonts / filename)))
    pdfmetrics.registerFontFamily(
        "Vera",
        normal="Vera",
        bold="VeraBd",
        italic="Vera",
        boldItalic="VeraBd",
    )
