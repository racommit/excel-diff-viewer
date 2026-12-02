"""Exceptions raised by the comparison pipeline."""


class CompareError(Exception):
    """A problem the user can understand and fix (bad file, unsupported format...)."""


class CompareCancelled(Exception):
    """Raised when the user cancels a running comparison."""
