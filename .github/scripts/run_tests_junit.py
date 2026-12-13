#!/usr/bin/env python3
"""Run the standard unittest suite and write a JUnit XML report without wrapping stdout."""
from __future__ import annotations

import sys
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


class RecordingResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = {}
        self.started = {}

    def startTest(self, test):
        super().startTest(test)
        key = test.id()
        self.started[key] = time.monotonic()
        self.records[key] = {
            "id": key, "status": "passed", "message": "", "trace": "",
            "time": 0.0,
        }

    def _record(self, test, status, err=None, message=""):
        record = self.records[test.id()]
        if status != "passed" or record["status"] == "passed":
            record["status"] = status
        if err is not None:
            record["trace"] = self._exc_info_to_string(err, test)
            record["message"] = str(err[1])
        elif message:
            record["message"] = message

    def stopTest(self, test):
        self.records[test.id()]["time"] = time.monotonic() - self.started[test.id()]
        super().stopTest(test)

    def addSuccess(self, test):
        self._record(test, "passed")
        super().addSuccess(test)

    def addFailure(self, test, err):
        self._record(test, "failure", err)
        super().addFailure(test, err)

    def addError(self, test, err):
        self._record(test, "error", err)
        super().addError(test, err)

    def addSkip(self, test, reason):
        self._record(test, "skipped", message=reason)
        super().addSkip(test, reason)

    def addExpectedFailure(self, test, err):
        self._record(test, "skipped", err, "expected failure")
        super().addExpectedFailure(test, err)

    def addUnexpectedSuccess(self, test):
        self._record(test, "failure", message="unexpected success")
        super().addUnexpectedSuccess(test)

    def addSubTest(self, test, subtest, err):
        if err is not None:
            status = "failure" if issubclass(err[0], test.failureException) else "error"
            self._record(test, status, err, self._subtest_message(subtest))
        super().addSubTest(test, subtest, err)

    @staticmethod
    def _subtest_message(subtest):
        params = getattr(subtest, "params", None)
        return f"subtest {params}" if params else "subtest"


def write_junit(result: RecordingResult, destination: Path) -> None:
    records = list(result.records.values())
    counts = {
        "tests": len(records),
        "failures": sum(item["status"] == "failure" for item in records),
        "errors": sum(item["status"] == "error" for item in records),
        "skipped": sum(item["status"] == "skipped" for item in records),
    }
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite", {
        "name": "Y-LAI Python engine tests",
        **{key: str(value) for key, value in counts.items()},
        "time": f"{sum(item['time'] for item in records):.3f}",
    })
    for item in records:
        classname, _, name = item["id"].rpartition(".")
        case = ET.SubElement(suite, "testcase", {
            "classname": classname or "tests",
            "name": name or item["id"],
            "time": f"{item['time']:.3f}",
        })
        if item["status"] == "skipped":
            ET.SubElement(case, "skipped", {"message": item["message"]})
        elif item["status"] in ("failure", "error"):
            tag = item["status"]
            node = ET.SubElement(case, tag, {"message": item["message"]})
            node.text = item["trace"] or item["message"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(destination, encoding="utf-8", xml_declaration=True)


def main() -> int:
    loader = unittest.defaultTestLoader
    suite = loader.discover(str(ROOT / "tests"), pattern="test*.py", top_level_dir=str(ROOT))
    runner = unittest.TextTestRunner(verbosity=2, resultclass=RecordingResult)
    result = runner.run(suite)
    report = ROOT / "test-results" / "junit.xml"
    write_junit(result, report)
    print(
        f"JUnit report: {report.relative_to(ROOT)} "
        f"({len(result.records)} tests, {len(result.failures)} failures, "
        f"{len(result.errors)} errors, {len(result.skipped)} skipped)"
    )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
