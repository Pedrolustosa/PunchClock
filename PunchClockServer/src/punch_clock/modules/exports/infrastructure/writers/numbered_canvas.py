from collections.abc import Callable
from typing import Any

from reportlab.pdfgen.canvas import Canvas

FOOTER_FONT = "Helvetica"
FOOTER_SIZE = 8


class NumberedCanvas(Canvas):
    def __init__(
        self,
        *args: Any,
        page_label: Callable[[int, int], str],
        footer_x: float,
        footer_y: float,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._page_label = page_label
        self._footer_x = footer_x
        self._footer_y = footer_y
        self._pages: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self.setFont(FOOTER_FONT, FOOTER_SIZE)
            self.drawRightString(
                self._footer_x, self._footer_y, self._page_label(self._pageNumber, total)
            )
            super().showPage()
        super().save()
