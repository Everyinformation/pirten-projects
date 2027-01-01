"""Render a comparison. Custom renderers are registered per invocation."""

from collections.abc import Callable, Mapping
import json
import re

from .diff import DiffReport
from .errors import ReportError


Reporter = Callable[[DiffReport], str]


def single_line(value: str) -> str:
    """Keep user-supplied text from adding control codes or extra lines."""
    return "".join(c if c.isprintable() else json.dumps(c)[1:-1] for c in value)


def quote_path(path: str) -> str:
    """Use JSON quoting, also escaping non-printing Unicode line separators."""
    return single_line(json.dumps(path, ensure_ascii=False))


def text_report(report: DiffReport) -> str:
    if not report.changes:
        return "No changes."
    return "\n".join(
        f"{change.kind}\t{quote_path(change.path)}" for change in report.changes
    )


def json_report(report: DiffReport) -> str:
    return json.dumps({
        "old": report.old,
        "new": report.new,
        "changes": [
            {"kind": change.kind, "path": change.path} for change in report.changes
        ],
    })


def available_reporters(extra: Mapping[str, Reporter] | None = None) -> dict[str, Reporter]:
    """Copy the registry so one embedded call cannot affect later invocations."""
    formats = {"text": text_report, "json": json_report}
    if extra is not None:
        if not isinstance(extra, Mapping):
            raise ReportError("expected a mapping of report names to callables")
        for name, reporter in extra.items():
            if not isinstance(name, str) or not re.fullmatch("[a-z][a-z0-9_-]*", name):
                raise ReportError("report names must match [a-z][a-z0-9_-]*")
            if name in formats:
                raise ReportError(f"reserved report name: {name}")
            if not callable(reporter):
                raise ReportError(f"not a callable reporter: {name}")
            formats[name] = reporter
    return formats


def render(reporter: Reporter, report: DiffReport) -> str:
    # A plugin failure must not look like a successful comparison with no changes.
    try:
        output = reporter(report)
    except (Exception, SystemExit) as exc:
        # Exception text may contain file data or fail to render on its own.
        raise ReportError("report failed") from exc
    if not isinstance(output, str):
        raise ReportError("a reporter must return a string")
    return output
