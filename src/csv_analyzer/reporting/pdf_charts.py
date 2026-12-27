from reportlab.lib import colors
from reportlab.platypus import Flowable


class VectorBarChart(Flowable):
    def __init__(self, title: str, values: list[tuple[str, int]]) -> None:
        super().__init__()
        self.title = title
        self.values = values[:8]
        self.height = 46 + len(self.values) * 23

    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        self.width = available_width
        return self.width, self.height

    def draw(self) -> None:
        if not self.values:
            return
        canvas = self.canv
        label_width = min(165, self.width * 0.38)
        chart_width = max(60, self.width - label_width - 48)
        maximum = max(count for _, count in self.values) or 1
        canvas.saveState()
        canvas.setFont("VeraBd", 9)
        canvas.setFillColor(colors.HexColor("#18324b"))
        canvas.drawString(0, self.height - 13, self.title[:90])
        canvas.setFont("Vera", 8)
        for index, (label, count) in enumerate(self.values):
            y = self.height - 35 - index * 23
            canvas.setFillColor(colors.HexColor("#35495e"))
            canvas.drawString(0, y + 3, _shorten(label, 27))
            bar_width = chart_width * count / maximum
            canvas.setFillColor(colors.HexColor("#287c9e"))
            canvas.rect(label_width, y, bar_width, 12, stroke=0, fill=1)
            canvas.setFillColor(colors.HexColor("#18324b"))
            canvas.drawRightString(self.width, y + 2, str(count))
        canvas.restoreState()


def build_distribution_chart(column: dict[str, object]) -> VectorBarChart | None:
    histogram = column.get("histogram")
    if isinstance(histogram, list) and histogram:
        values = [
            (
                f"{_number(item['lower'])} - {_number(item['upper'])}",
                int(item["count"]),
            )
            for item in histogram
        ]
        return VectorBarChart(f"{column['name']}: numeric distribution", values)

    frequencies = column.get("frequencies")
    if isinstance(frequencies, list) and frequencies:
        values = [
            (str(item["value"]), int(item["count"]))
            for item in frequencies[:8]
        ]
        return VectorBarChart(f"{column['name']}: most frequent values", values)
    return None


def _number(value: object) -> str:
    if isinstance(value, (int, float)):
        return format(value, ".4g")
    return str(value)


def _shorten(value: str, limit: int) -> str:
    normalized = " ".join(value.split())
    return normalized if len(normalized) <= limit else normalized[: limit - 3] + "..."
