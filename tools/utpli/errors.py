"""Errors and exit codes shared by the CLI and library."""


class UtpliError(Exception):
    """A fatal generator error with a defined process exit code.

    Exit codes (AI-IMPLEMENTATION.md §4.2):
      0 success; 1 validation/lint error; 2 generation error; 3 drift detected.
    """

    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


class LintIssue:
    """One diagnostic: rule id, severity, spec path, location, message, fix."""

    def __init__(self, rule, severity, where, message, fix=""):
        self.rule = rule
        self.severity = severity  # "error" or "warning"
        self.where = where
        self.message = message
        self.fix = fix

    @property
    def error(self):
        return self.severity == "error"

    def __str__(self):
        text = f"{self.rule} {self.severity}: {self.where}: {self.message}"
        if self.fix:
            text += f"  Fix: {self.fix}"
        return text

    def as_dict(self):
        return {
            "rule": self.rule,
            "severity": self.severity,
            "where": self.where,
            "message": self.message,
            "fix": self.fix,
        }
