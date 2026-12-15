class Problem(Exception):
    """Public domain error with a safe, fixed message."""

    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail
        super().__init__(detail)


def required(value, resource: str):
    if value is None:
        raise Problem(404, f"{resource} not found")
    return value
