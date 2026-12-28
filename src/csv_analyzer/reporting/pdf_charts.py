from reportlab.lib import colors
from reportlab.platypus import Flowable


class VectorBarChart(Flowable):
    def __init__(self, title: str, values: list[tuple[str, int]]) -> None:
        super().__init__()
        self.title = title
        self.values = values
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


class CorrelationHeatmap(Flowable):
    def __init__(
        self,
        names: list[str],
        values: dict[tuple[str, str], float | None],
    ) -> None:
        super().__init__()
        self.names = names
        self.values = values
        self.cell_size = min(38, 300 / max(1, len(names)))
        self.label_height = 78
        self.height = self.label_height + len(names) * self.cell_size + 25

    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        self.width = available_width
        self.label_width = min(95, available_width * 0.25)
        return self.width, self.height

    def draw(self) -> None:
        if len(self.names) < 2:
            return
        canvas = self.canv
        matrix_left = self.label_width
        matrix_top = self.height - self.label_height - 18
        canvas.saveState()
        canvas.setFont("VeraBd", 9)
        canvas.setFillColor(colors.HexColor("#18324b"))
        canvas.drawString(0, self.height - 11, "Correlation heatmap (Pearson r)")
        canvas.setFont("Vera", 7)
        for column_index, name in enumerate(self.names):
            x = matrix_left + column_index * self.cell_size + self.cell_size / 2
            canvas.saveState()
            canvas.translate(x, matrix_top + 3)
            canvas.rotate(55)
            canvas.drawString(0, 0, _shorten(name, 19))
            canvas.restoreState()
        for row_index, row_name in enumerate(self.names):
            y = matrix_top - (row_index + 1) * self.cell_size
            canvas.setFillColor(colors.HexColor("#35495e"))
            canvas.drawRightString(self.label_width - 5, y + self.cell_size / 2 - 2, _shorten(row_name, 16))
            for column_index, column_name in enumerate(self.names):
                x = matrix_left + column_index * self.cell_size
                correlation = self.values.get((row_name, column_name))
                canvas.setFillColor(_correlation_color(correlation))
                canvas.rect(
                    x,
                    y,
                    self.cell_size,
                    self.cell_size,
                    stroke=1,
                    fill=1,
                )
                if correlation is not None:
                    canvas.setFillColor(colors.HexColor("#18324b"))
                    canvas.setFont("Vera", 6)
                    canvas.drawCentredString(
                        x + self.cell_size / 2,
                        y + self.cell_size / 2 - 2,
                        f"{correlation:.2f}",
                    )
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
        return VectorBarChart(
            f"{column['name']}: most frequent values",
            values[:8],
        )
    return None


def build_correlation_heatmap(
    columns: list[dict[str, object]],
    correlations: list[dict[str, object]],
) -> CorrelationHeatmap | None:
    names = [
        str(column["name"])
        for column in columns
        if column["statistics_status"] == "available"
        and column["inferred_type"] in {"integer", "number"}
        and column.get("analysis_role") not in {"identifier", "constant"}
    ][:8]
    if len(names) < 2:
        return None
    values: dict[tuple[str, str], float | None] = {
        (name, name): 1.0 for name in names
    }
    for item in correlations:
        left = str(item["left_column"])
        right = str(item["right_column"])
        if left in names and right in names:
            value = item["pearson_r"]
            values[(left, right)] = value
            values[(right, left)] = value
    return CorrelationHeatmap(names, values)


def _correlation_color(value: float | None) -> colors.Color:
    if value is None:
        return colors.HexColor("#e6ebf0")
    strength = min(1.0, abs(value))
    target = (40, 124, 158) if value >= 0 else (201, 102, 82)
    channels = tuple(
        round(255 + (channel - 255) * strength)
        for channel in target
    )
    return colors.Color(*(channel / 255 for channel in channels))


def _number(value: object) -> str:
    if isinstance(value, (int, float)):
        return format(value, ".4g")
    return str(value)


def _shorten(value: str, limit: int) -> str:
    normalized = " ".join(value.split())
    return normalized if len(normalized) <= limit else normalized[: limit - 3] + "..."
