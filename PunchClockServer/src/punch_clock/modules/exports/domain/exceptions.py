from punch_clock.shared.exceptions import BusinessRuleError


class ExportTooLargeError(BusinessRuleError):
    def __init__(self, limit: int) -> None:
        super().__init__(
            f"The export would include more than {limit} rows. "
            "Shorten the period or refine the filters."
        )
        self.limit = limit


class MissingLabelError(KeyError):
    def __init__(self, lang: str, key: str) -> None:
        super().__init__(f"Missing export label '{key}' for language '{lang}'.")
        self.lang = lang
        self.key = key
