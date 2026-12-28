class RuleError(ValueError):
    """Something the student asked for is not allowed. The message is safe to show."""


class NotFound(Exception):
    """The student has no such record. Also used when it belongs to someone else."""

    def __init__(self, what):
        super().__init__(f"{what} not found")
