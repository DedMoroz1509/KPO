"""Create a stage-ready quality metrics snapshot from CI reports."""

import json
import os
import subprocess
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

REPORTS = Path("reports")
REPORTS.mkdir(exist_ok=True)


def read_json(name, default):
    path = REPORTS / name
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return default


def test_counts():
    path = REPORTS / "junit.xml"
    if not path.exists():
        return {"passed": None, "failed": None, "skipped": None, "duration_seconds": None}
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    cases = [case for suite in suites for case in suite.findall("testcase")]
    tests = len(cases)
    failed = sum(
        case.find("failure") is not None or case.find("error") is not None for case in cases
    )
    skipped = sum(case.find("skipped") is not None for case in cases)
    return {
        "passed": tests - failed - skipped,
        "failed": failed,
        "skipped": skipped,
        "duration_seconds": round(sum(float(s.get("time", 0)) for s in suites), 2),
    }


def git_output(*args):
    try:
        safe = str(Path.cwd().resolve()).replace("\\", "/")
        return subprocess.check_output(
            ["git", "-c", f"safe.directory={safe}", *args],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except subprocess.CalledProcessError:
        return None


def git_number(*args):
    result = git_output(*args)
    return int(result) if result is not None else None


def main():
    eslint = read_json("eslint.json", None)
    ruff = read_json("ruff.json", None)
    coverage = read_json("coverage.json", {}).get("totals", {})
    radon = read_json("radon.json", {})
    complexities = [block["complexity"] for blocks in radon.values() for block in blocks]
    started = REPORTS / "started_at.txt"
    elapsed = (
        round(time.time() - float(started.read_text().strip()), 2) if started.exists() else None
    )
    stage = os.getenv("STAGE_NAME", "continuous")
    metrics = {
        "stage": stage,
        "measured_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": os.getenv("GITHUB_SHA") or git_output("rev-parse", "HEAD"),
        "lint": {
            "ruff_errors": len(ruff) if isinstance(ruff, list) else None,
            "eslint_errors": sum(item.get("errorCount", 0) for item in eslint)
            if isinstance(eslint, list)
            else None,
            "eslint_warnings": sum(item.get("warningCount", 0) for item in eslint)
            if isinstance(eslint, list)
            else None,
        },
        "coverage": {
            "lines_percent": round(coverage["percent_statements_covered"], 2)
            if "percent_statements_covered" in coverage
            else None,
            "branches_covered": coverage.get("covered_branches"),
            "branches_total": coverage.get("num_branches"),
            "branches_percent": round(coverage["percent_branches_covered"], 2)
            if "percent_branches_covered" in coverage
            else None,
        },
        "tests": test_counts(),
        "complexity": {
            "average": round(sum(complexities) / len(complexities), 2) if complexities else None,
            "maximum": max(complexities, default=None),
        },
        "process": {
            "commits_last_7_days": git_number("rev-list", "--count", "--since=7 days ago", "HEAD"),
            "pipeline_duration_seconds": elapsed,
        },
    }
    (REPORTS / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    rows = [
        ("Этап", stage),
        ("Ошибки Ruff", metrics["lint"]["ruff_errors"]),
        (
            "Ошибки / предупреждения ESLint",
            f"{metrics['lint']['eslint_errors']} / {metrics['lint']['eslint_warnings']}",
        ),
        ("Покрытие строк, %", metrics["coverage"]["lines_percent"]),
        (
            "Покрытые ветви / всего",
            f"{metrics['coverage']['branches_covered']} / {metrics['coverage']['branches_total']}",
        ),
        ("Покрытие ветвей, %", metrics["coverage"]["branches_percent"]),
        (
            "Тесты пройдены / провалены",
            f"{metrics['tests']['passed']} / {metrics['tests']['failed']}",
        ),
        ("Время тестов, с", metrics["tests"]["duration_seconds"]),
        (
            "Средняя / максимальная сложность",
            f"{metrics['complexity']['average']} / {metrics['complexity']['maximum']}",
        ),
        ("Коммитов за 7 дней", metrics["process"]["commits_last_7_days"]),
        ("Длительность CI, с", elapsed),
    ]
    markdown = "# Метрики качества\n\n| Показатель | Значение |\n| --- | ---: |\n" + "".join(
        f"| {label} | {value if value is not None else 'нет данных'} |\n" for label, value in rows
    )
    (REPORTS / "metrics.md").write_text(markdown, encoding="utf-8")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
            summary.write(markdown)
    print(markdown)


if __name__ == "__main__":
    main()
