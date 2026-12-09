"""Check authored Git commit subjects against the project's convention."""

import argparse
import re
import subprocess
import sys
from pathlib import Path

PATTERN = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)"
    r"(\([a-z0-9._/-]+\))?(!)?: .{1,72}$"
)
ZERO_SHA = "0" * 40


def git(*args):
    safe = str(Path.cwd().resolve()).replace("\\", "/")
    return subprocess.check_output(
        ["git", "-c", f"safe.directory={safe}", *args], text=True, encoding="utf-8"
    ).strip()


def subjects(base, head):
    if not base or base == ZERO_SHA:
        try:
            base = git("merge-base", head, "origin/main")
        except subprocess.CalledProcessError:
            base = git("rev-list", "--max-parents=0", head).splitlines()[0]
    return git("log", "--format=%s", f"{base}..{head}").splitlines()


def valid(subject):
    return bool(PATTERN.fullmatch(subject)) or subject.startswith("Merge pull request #")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--message-file", type=Path)
    parser.add_argument("--base")
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args()
    messages = (
        [args.message_file.read_text(encoding="utf-8").splitlines()[0]]
        if args.message_file
        else subjects(args.base, args.head)
    )
    invalid = [message for message in messages if not valid(message)]
    if invalid:
        for message in invalid:
            print(f"Некорректный коммит: {message}", file=sys.stderr)
        print("Формат: feat(scope): краткое описание", file=sys.stderr)
        return 1
    print(f"Проверено сообщений коммитов: {len(messages)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
