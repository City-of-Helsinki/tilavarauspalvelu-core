import os
import re
import subprocess  # noqa: S404
import sys
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import pytest
from django.conf import settings
from graphene_django_extensions.testing import parametrize_helper

if TYPE_CHECKING:
    from collections.abc import Callable

SCRIPT = Path(settings.BASE_DIR).parent / ".agents" / "hooks" / "review-lint"

API = "backend/tilavarauspalvelu/api/example.py"
TEST = "backend/tests/test_example.py"


# ── Helpers ──


class Repository(NamedTuple):
    root: Path

    def git(self, *args: str) -> str:
        identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
        command = ["git", *identity, *args]
        result = subprocess.run(  # noqa: S603
            command, cwd=self.root, env=clean_environment(), check=True, capture_output=True, text=True
        )
        return result.stdout.strip()

    def write(self, *, path: str, source: str) -> None:
        file_path = self.root / path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(source, encoding="utf-8")

    def commit(self) -> str:
        self.git("add", "--all")
        self.git("commit", "--message", "Example")
        return self.git("rev-parse", "HEAD")

    def lint(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603
            [sys.executable, str(SCRIPT), *args],
            cwd=self.root,
            env=clean_environment(),
            check=False,
            capture_output=True,
            text=True,
        )


def clean_environment() -> dict[str, str]:
    """Leave out the git settings of the user, and the git variables that a git hook sets."""
    environment = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    return environment | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


def reported(output: str) -> list[str]:
    """Return each match as `<line> <rule>`."""
    return [f"{line} {rule}" for line, rule in re.findall(r"^\S+?:(\d+) \[([\w-]+)\] .+$", output, re.MULTILINE)]


def create_repository(root: Path) -> Repository:
    root.mkdir(exist_ok=True)
    repository = Repository(root=root)
    repository.git("init", "--initial-branch", "main")
    repository.write(path="backend/README.md", source="Example\n")
    repository.commit()
    return repository


@pytest.fixture
def repository(tmp_path: Path) -> Repository:
    return create_repository(tmp_path)


@pytest.fixture(scope="module")
def shared_repository(tmp_path_factory: pytest.TempPathFactory) -> Repository:
    """One repository for the rule tests, since it is slow to create. Use it only through `lint_source`."""
    return create_repository(tmp_path_factory.mktemp("repository"))


@pytest.fixture
def lint_source(shared_repository: Repository) -> Callable[..., subprocess.CompletedProcess[str]]:
    def lint(*, path: str, source: str) -> subprocess.CompletedProcess[str]:
        shared_repository.write(path=path, source=source)
        try:
            return shared_repository.lint()
        finally:
            (shared_repository.root / path).unlink()

    return lint


# ── Rules ──


class RuleParams(NamedTuple):
    path: str
    source: str
    expected: list[str]


@pytest.mark.parametrize(
    **parametrize_helper({
        "inline-call nested": RuleParams(API, "run(first(second()))\n", ["1 inline-call"]),
        "inline-call comparison": RuleParams(API, "x = first(second()) == 1\n", ["1 inline-call"]),
        "inline-call simple": RuleParams(API, "run(first())\n", []),
        "inline-call one query": RuleParams(API, "run(Unit.objects.filter(day=local_date()))\n", []),
        "inline-call in an f-string": RuleParams(API, 'run(f"{first(second())}")\n', ["1 inline-call"]),
        "inline-call awaited": RuleParams(
            API, "async def send():\n    run(await first(second()))\n", ["2 inline-call"]
        ),
        "inline-call with an operator": RuleParams(
            API, "run(not first(second()), 1 + third(second()))\n", ["1 inline-call", "1 inline-call"]
        ),
        "inline-call in a boolean operation": RuleParams(API, "run(x or first(second()))\n", ["1 inline-call"]),
        "inline-call in a conditional expression": RuleParams(
            API, "run(first(second()) if x else third(second()))\n", ["1 inline-call"]
        ),
        "inline-call in the condition of a conditional expression": RuleParams(
            API, "run(x if first(second()) else y)\n", ["1 inline-call"]
        ),
        "inline-call in a list": RuleParams(API, "run([first(second())])\n", ["1 inline-call"]),
        "inline-call in a dict": RuleParams(API, 'run({"name": first(second())})\n', ["1 inline-call"]),
        "inline-call in a dict key": RuleParams(API, "run({first(second()): 1, **other})\n", ["1 inline-call"]),
        "inline-call in an index": RuleParams(API, "run(items[first(second())])\n", ["1 inline-call"]),
        "inline-call in a slice": RuleParams(API, "run(items[first(second()):])\n", ["1 inline-call"]),
        "inline-call simple call in an index": RuleParams(API, "run(items[first()])\n", []),
        "inline-call attribute of the result": RuleParams(API, "run(first(second()).name)\n", ["1 inline-call"]),
        "inline-call item of the result": RuleParams(API, "run(first(second())[0])\n", ["1 inline-call"]),
        "inline-call simple calls in a list": RuleParams(API, "run([first(), second().name])\n", []),
        "inline-call unpacked": RuleParams(API, "run(*first(second()))\n", ["1 inline-call"]),
        "inline-call method on each item": RuleParams(API, 'run(any(item.startswith("a") for item in items))\n', []),
        "inline-call iterable of a comprehension": RuleParams(
            API, "run(any(item for item in second()))\n", ["1 inline-call"]
        ),
        "inline-call lambda": RuleParams(API, 'run(sorted(items, key=lambda item: item.get("a")))\n', []),
        "inline-call class": RuleParams(API, "run(first(Value(1)))\n", []),
        "inline-call built-in": RuleParams(API, "run(first(len(items)))\n", []),
        "inline-call query in a query": RuleParams(
            API, "run(Unit.objects.filter(pk__in=Space.objects.filter(pk=1)))\n", ["1 inline-call"]
        ),
        "inline-call in a test": RuleParams(TEST, "run(first(second()))\n", []),
        "abbreviated-name variable": RuleParams(API, "idx = 1\n", ["1 abbreviated-name"]),
        "abbreviated-name exception": RuleParams(
            API, "try:\n    run()\nexcept ExampleError as e:\n    raise\n", ["3 abbreviated-name"]
        ),
        "abbreviated-name full": RuleParams(API, "index = 1\n", []),
        "abbreviated-name argument": RuleParams(API, "def run(ctx): ...\n", ["1 abbreviated-name"]),
        "abbreviated-name argument of a framework method": RuleParams(
            API, "class Example(Base):\n    def run(self, ctx): ...\n", []
        ),
        "abbreviated-name argument of a class without a base class": RuleParams(
            API, "class Example:\n    def run(self, ctx): ...\n", ["2 abbreviated-name"]
        ),
        "abbreviated-name only read": RuleParams(API, "run(idx)\n", []),
    })
)
def test_review_lint__rules(
    lint_source: Callable[..., subprocess.CompletedProcess[str]], path: str, source: str, expected: list[str]
) -> None:
    result = lint_source(path=path, source=source)

    assert result.stderr == ""
    assert reported(result.stdout) == expected
    assert result.returncode == bool(expected)


@pytest.mark.parametrize("name", ["cnt", "ctx", "err", "ex", "exc", "fmt", "idx", "num", "res", "ru", "tmp", "val"])
def test_review_lint__abbreviated_name__each_name(
    lint_source: Callable[..., subprocess.CompletedProcess[str]], name: str
) -> None:
    result = lint_source(path=API, source=f"{name} = 1\n")

    assert reported(result.stdout) == ["1 abbreviated-name"]


# ── Checked lines ──


def test_review_lint__output(repository: Repository) -> None:
    repository.write(path=API, source="idx = 1\n")

    result = repository.lint()

    assert result.stdout == f"{API}:1 [abbreviated-name] Write the name in full, such as `index`.\n"


@pytest.mark.parametrize(
    ("source", "expression"),
    [
        ("run(1 + first(second()))\n", "first(second())"),
        ("run(x or first(second()))\n", "x or first(second())"),
        ("run(first(second(x)) if x else None)\n", "first(second(x)) if x else None"),
    ],
)
def test_review_lint__output__inline_call(repository: Repository, source: str, expression: str) -> None:
    repository.write(path=API, source=source)

    result = repository.lint()

    message = f"Assign the result of `{expression}` to a variable before you pass it."
    assert result.stdout == f"{API}:1 [inline-call] {message}\n"


@pytest.mark.parametrize(
    ("source", "advice"),
    [
        (
            "y = x and first(second(x)) == 1\n",
            "compare it. Python does not always run it here, so assign it inside an `if` statement.",
        ),
        (
            "y = first(second(x)) == 1 if x else None\n",
            "compare it. Python does not always run it here, so assign it inside an `if` statement.",
        ),
        (
            "x and run(name=first(second(x)))\n",
            "pass it. Python does not always run it here, so assign it inside an `if` statement.",
        ),
        ("y = first(second(x)) == 1 and x\n", "compare it."),
        ("y = 1 if first(second(x)) == 1 else 2\n", "compare it."),
    ],
)
def test_review_lint__output__inline_call_that_python_can_skip(
    repository: Repository, source: str, advice: str
) -> None:
    repository.write(path=API, source=source)

    result = repository.lint()

    message = f"Assign the result of `first(second(x))` to a variable before you {advice}"
    assert result.stdout == f"{API}:1 [inline-call] {message}\n"


@pytest.mark.parametrize("rules", ["abbreviated-name", "inline-call, abbreviated-name"])
def test_review_lint__ignore_comment(repository: Repository, rules: str) -> None:
    repository.write(path=API, source=f"idx = 1  # review-lint: ignore[{rules}] Example.\n")

    result = repository.lint()

    assert result.stdout == ""
    assert result.returncode == 0


@pytest.mark.parametrize(
    "comment",
    [
        "# review-lint: ignore",
        "# review-lint: ignore Example.",
        "# review-lint: ignore[abbreviated-name]",
        "# review-lint: ignore[inline-call] Example.",
    ],
)
def test_review_lint__ignore_comment__without_the_rule_or_the_reason(repository: Repository, comment: str) -> None:
    repository.write(path=API, source=f"idx = 1  {comment}\n")

    result = repository.lint()

    assert reported(result.stdout) == ["1 abbreviated-name"]


def test_review_lint__only_added_lines(repository: Repository) -> None:
    repository.write(path=API, source="idx = 1\n")
    repository.commit()
    repository.write(path=API, source="idx = 1\nerr = 2\n")

    result = repository.lint()

    assert reported(result.stdout) == ["2 abbreviated-name"]


def test_review_lint__added_line_inside_a_match(repository: Repository) -> None:
    repository.write(path=API, source="run(\n    first(\n        1,\n    )\n)\n")
    repository.commit()
    repository.write(path=API, source="run(\n    first(\n        second(),\n    )\n)\n")

    result = repository.lint()

    assert reported(result.stdout) == ["2 inline-call"]


def test_review_lint__files_outside_the_backend_are_not_checked(repository: Repository) -> None:
    repository.write(path="scripts/example.py", source="idx = 1\n")

    result = repository.lint(".")

    assert result.stdout == ""
    assert result.returncode == 0


@pytest.mark.parametrize("name", ["äö.py", "with space.py"])
def test_review_lint__file_name(repository: Repository, name: str) -> None:
    path = f"backend/{name}"
    repository.write(path=path, source="idx = 1\n")
    repository.commit()
    repository.write(path=path, source="idx = 1\nerr = 2\n")

    result = repository.lint()

    assert result.stdout == f"{path}:2 [abbreviated-name] Write the name in full, such as `error`.\n"


def test_review_lint__deleted_file(repository: Repository) -> None:
    repository.write(path=API, source="idx = 1\n")
    repository.commit()
    (repository.root / API).unlink()

    result = repository.lint()

    assert result.stdout == ""
    assert result.returncode == 0


def test_review_lint__moved_file(repository: Repository) -> None:
    repository.write(path=API, source="idx = 1\nerr = 2\nvalue = 3\n")
    repository.commit()
    path = "backend/utils/example.py"
    repository.write(path=path, source="idx = 1\nerr = 2\nval = 3\n")
    (repository.root / API).unlink()
    repository.git("add", "--all")

    result = repository.lint(path)

    assert reported(result.stdout) == ["3 abbreviated-name"]


@pytest.mark.parametrize("path", ["tilavarauspalvelu/api/example.py", "backend/unknown.py", "../example.py"])
def test_review_lint__unknown_path(repository: Repository, path: str) -> None:
    repository.write(path=API, source="idx = 1\n")

    result = repository.lint(path)

    assert result.stdout == ""
    assert result.stderr == f"review-lint: found no `{path}`. Give the path from the repository root.\n"
    assert result.returncode == 1


def test_review_lint__unknown_path_in_the_head(repository: Repository) -> None:
    repository.write(path=API, source="idx = 1\n")

    result = repository.lint("--head", "HEAD", API)

    assert result.stderr == f"review-lint: found no `{API}`. Give the path from the repository root.\n"
    assert result.returncode == 1


def test_review_lint__only_the_given_path(repository: Repository) -> None:
    repository.write(path=API, source="idx = 1\n")
    repository.write(path="backend/utils/example.py", source="err = 1\n")

    result = repository.lint("backend/utils")

    assert reported(result.stdout) == ["1 abbreviated-name"]
    assert result.stdout.startswith("backend/utils/example.py:1 ")


def test_review_lint__branch_is_compared_with_the_merge_base(repository: Repository) -> None:
    repository.git("switch", "--create", "feature")
    repository.write(path=API, source="idx = 1\n")
    repository.commit()

    result = repository.lint()

    assert reported(result.stdout) == ["1 abbreviated-name"]


def test_review_lint__origin_main_is_used_before_the_local_main(repository: Repository) -> None:
    repository.git("switch", "--create", "feature")
    repository.write(path=API, source="idx = 1\n")
    origin_main = repository.commit()
    repository.git("update-ref", "refs/remotes/origin/main", origin_main)
    repository.write(path=API, source="idx = 1\nerr = 2\n")
    repository.commit()

    result = repository.lint()

    assert reported(result.stdout) == ["2 abbreviated-name"]


def test_review_lint__base_head_checks_only_uncommitted_changes(repository: Repository) -> None:
    repository.git("switch", "--create", "feature")
    repository.write(path=API, source="idx = 1\n")
    repository.commit()
    repository.write(path=API, source="idx = 1\nerr = 2\n")

    result = repository.lint("--base", "HEAD")

    assert reported(result.stdout) == ["2 abbreviated-name"]


def test_review_lint__head_is_checked_without_the_working_tree(repository: Repository) -> None:
    base = repository.git("rev-parse", "HEAD")
    repository.git("switch", "--create", "feature")
    repository.write(path=API, source="idx = 1\n")
    head = repository.commit()
    repository.write(path=API, source="idx = 1\nerr = 2\n")

    result = repository.lint("--base", base, "--head", head)

    assert reported(result.stdout) == ["1 abbreviated-name"]


def test_review_lint__head_without_base(repository: Repository) -> None:
    repository.git("switch", "--create", "feature")
    repository.write(path=API, source="idx = 1\n")
    repository.commit()
    repository.git("switch", "main")

    result = repository.lint("--head", "feature")

    assert reported(result.stdout) == ["1 abbreviated-name"]


def test_review_lint__change_in_the_base_after_the_merge_base(repository: Repository) -> None:
    repository.write(path=API, source="idx = 1\n")
    repository.commit()
    repository.git("branch", "feature")
    repository.write(path=API, source="index = 1\n")
    repository.commit()
    repository.git("switch", "feature")

    result = repository.lint("--base", "main")

    assert result.stdout == ""
    assert result.returncode == 0


def test_review_lint__no_merge_base(repository: Repository) -> None:
    repository.git("branch", "--move", "main", "other")

    result = repository.lint()

    message = "review-lint: found no merge base with origin/main or main. Give another base with --base.\n"
    assert result.stderr == message
    assert result.returncode == 1


@pytest.mark.parametrize("option", ["--base", "--head"])
def test_review_lint__unknown_commit(repository: Repository, option: str) -> None:
    result = repository.lint(option, "unknown")

    assert result.stdout == ""
    assert result.stderr == "review-lint: `unknown` is not a commit in this repository.\n"
    assert result.returncode == 1


def test_review_lint__file_with_a_syntax_error(repository: Repository) -> None:
    repository.write(path=API, source="def run(:\n")

    result = repository.lint()

    message = "review-lint did not check these files, because they have a syntax error:"
    assert result.stderr == f"{message}\n{API}:1 invalid syntax\n"
    assert result.returncode == 1
