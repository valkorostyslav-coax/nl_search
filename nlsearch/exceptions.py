class TranslatorError(Exception):
    """No usable translation; the UI falls back to the filter form."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


class BadRequest(Exception):
    pass


class DateResolutionError(ValueError):
    pass
