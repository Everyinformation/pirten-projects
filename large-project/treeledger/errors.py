"""Expected failures that the CLI can report without a traceback."""


class LedgerError(Exception):
    """A user-facing TreeLedger operation failed."""


class ScanError(LedgerError):
    """A complete file inventory could not be obtained."""


class PolicyError(LedgerError, ValueError):
    """Scan rules or the requested comparison are incompatible."""


class StorageError(LedgerError):
    """The snapshot database could not satisfy a request."""


class ReportError(LedgerError):
    """A report could not be registered or rendered."""
