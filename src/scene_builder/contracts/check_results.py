"""The result of one measurement: what was measured, the limit, and pass or fail."""

from __future__ import annotations

from pydantic import BaseModel


class CheckResult(BaseModel):
    check: str
    applied_to: str
    passed: bool
    measured: str
    limit: str
    advice: str = ""

    def line(self) -> str:
        mark = "PASS" if self.passed else "FAIL"
        return f"{mark} {self.check} [{self.applied_to}] measured {self.measured}, needs {self.limit}"


def failed(results: list[CheckResult]) -> list[CheckResult]:
    return [r for r in results if not r.passed]


def share_passed(results: list[CheckResult]) -> float:
    return sum(r.passed for r in results) / len(results) if results else 0.0
