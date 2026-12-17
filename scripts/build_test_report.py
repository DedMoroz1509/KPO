"""Summarize JUnit and coverage artifacts for laboratory work 7."""

import json
import os
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPORTS = Path("reports")
REPORTS.mkdir(exist_ok=True)


def read_tests():
    source = REPORTS / "junit.xml"
    if not source.exists():
        return None, [], []
    root = ET.parse(source).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    cases = [case for suite in suites for case in suite.findall("testcase")]
    failures = []
    for case in cases:
        problem = case.find("failure")
        if problem is None:
            problem = case.find("error")
        if problem is not None:
            failures.append(
                (case.get("classname", ""), case.get("name", ""), problem.get("message", ""))
            )
    return suites, cases, failures


def read_coverage():
    source = REPORTS / "coverage.json"
    if not source.exists():
        return {}
    return json.loads(source.read_text(encoding="utf-8")).get("totals", {})


def display_number(value):
    return f"{value:.2f}" if value is not None else "нет данных"


def main():
    suites, cases, failures = read_tests()
    coverage = read_coverage()
    frontend_outcome = os.getenv("FRONTEND_TEST_OUTCOME", "не запускалась")
    front = {
        "success": "пройдена",
        "failure": "ошибка",
        "skipped": "пропущена",
    }.get(frontend_outcome, frontend_outcome)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = [
        "# Отчёт об автоматическом тестировании",
        "",
        f"Дата (UTC): {now}",
        f"Коммит: {os.getenv('GITHUB_SHA', 'локальный запуск')}",
        "",
    ]
    if suites is None:
        lines += ["JUnit XML не создан: результаты серверных тестов недоступны.", ""]
    else:
        failed = len(failures)
        skipped = sum(case.find("skipped") is not None for case in cases)
        total_with_subtests = sum(int(suite.get("tests", 0)) for suite in suites)
        subtests = max(total_with_subtests - len(cases), 0)
        duration = sum(float(suite.get("time", 0)) for suite in suites)
        lines += [
            "## Итог",
            "",
            "| Показатель | Результат |",
            "| --- | ---: |",
            f"| Пройдено | {len(cases) - failed - skipped} |",
            f"| Дополнительных подслучаев | {subtests} |",
            f"| Ошибок | {failed} |",
            f"| Пропущено | {skipped} |",
            f"| Время тестов | {duration:.2f} с |",
            f"| Проверка отрисовки React | {front} |",
            f"| Покрытие строк Python | {display_number(coverage.get('percent_statements_covered'))} % |",
            f"| Покрытие ветвей Python | {display_number(coverage.get('percent_branches_covered'))} % |",
            "",
            "Покрытие относится к серверному пакету `budget`. Проверка React учитывается отдельно от числа тестов в JUnit XML.",
            "",
            "## Наборы тестов",
            "",
            "| Набор | Сценариев |",
            "| --- | ---: |",
        ]
        counts = defaultdict(int)
        for case in cases:
            counts[case.get("classname", "без имени")] += 1
        lines += [f"| {name} | {count} |" for name, count in sorted(counts.items())]
        lines += [""]
        if failures:
            lines += ["## Ошибки", ""]
            lines += [
                f"- `{classname}.{name}`: {message or 'подробности в junit.xml'}"
                for classname, name, message in failures
            ]
            lines += [""]
    lines += [
        "Исходные файлы: `junit.xml`, `coverage.json`, `coverage.xml`; HTML-отчёт покрытия — каталог `htmlcov/`.",
        "",
    ]
    text = "\n".join(lines)
    (REPORTS / "test-report.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
