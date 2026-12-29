import json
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
MIGRATION = "backend/tilavarauspalvelu/migrations/0001_example.py"
MODEL = "backend/tilavarauspalvelu/models/example/model.py"
SERVICE = "backend/tilavarauspalvelu/services/example.py"
SIGNALS = "backend/tilavarauspalvelu/signals.py"
TEST = "backend/tests/test_example.py"
DATE_UTILS = "backend/utils/date_utils.py"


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

    def lint(self, *args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603
            [sys.executable, str(SCRIPT), *args],
            cwd=self.root,
            env=clean_environment(),
            input=stdin,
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
        "local-datetime keyword": RuleParams(
            API, "datetime(2024, 1, 1, tzinfo=DEFAULT_TIMEZONE)\n", ["1 local-datetime"]
        ),
        "local-datetime positional": RuleParams(
            API, "datetime(2024, 1, 1, 0, 0, 0, 0, DEFAULT_TIMEZONE)\n", ["1 local-datetime"]
        ),
        "local-datetime combine keyword": RuleParams(
            API, "datetime.combine(day, time, tzinfo=DEFAULT_TIMEZONE)\n", ["1 local-datetime"]
        ),
        "local-datetime combine positional": RuleParams(
            API, "datetime.combine(day, time, DEFAULT_TIMEZONE)\n", ["1 local-datetime"]
        ),
        "local-datetime utc": RuleParams(API, "datetime.combine(day, time, UTC)\n", []),
        "local-datetime fold": RuleParams(API, "datetime(2024, 1, 1, tzinfo=DEFAULT_TIMEZONE, fold=1)\n", []),
        "local-datetime in the date helpers": RuleParams(
            DATE_UTILS, "datetime(2024, 1, 1, tzinfo=DEFAULT_TIMEZONE)\n", []
        ),
        "freeze-time-offset missing": RuleParams(TEST, 'freeze_time("2024-01-01")\n', ["1 freeze-time-offset"]),
        "freeze-time-offset given": RuleParams(TEST, 'freeze_time("2024-01-01T12:00:00+02:00")\n', []),
        "freeze-time-offset date without an offset in move_to": RuleParams(
            TEST, 'frozen_time.move_to("2024-01-01")\n', ["1 freeze-time-offset"]
        ),
        "freeze-time-offset move_to with an offset": RuleParams(
            TEST, 'frozen_time.move_to("2024-01-01T12:00:00Z")\n', []
        ),
        "freeze-time-offset variable": RuleParams(TEST, "freeze_time(NOW)\n", []),
        "keyword-only same type": RuleParams(API, "def run(a: int, b: int) -> None: ...\n", ["1 keyword-only"]),
        "keyword-only four arguments": RuleParams(API, "def run(a, b, c, d): ...\n", ["1 keyword-only"]),
        "keyword-only different types": RuleParams(API, "def run(a: int, b: str) -> None: ...\n", []),
        "keyword-only one positional argument of the same type": RuleParams(
            API, "def run(a: int, *, b: int) -> None: ...\n", ["1 keyword-only"]
        ),
        "keyword-only one positional argument of four": RuleParams(
            API, "def run(a, *, b, c, d): ...\n", ["1 keyword-only"]
        ),
        "keyword-only one positional argument of another type": RuleParams(
            API, "def run(a: int, *, b: str) -> None: ...\n", []
        ),
        "keyword-only framework method": RuleParams(
            API, "class Example(Base):\n    def run(self, a: int, b: int) -> None: ...\n", []
        ),
        "keyword-only in the date helpers": RuleParams(
            DATE_UTILS, "def run(a: int, b: int) -> None: ...\n", ["1 keyword-only"]
        ),
        "keyword-only decorated function": RuleParams(API, "@decorator\ndef run(a: int, b: int) -> None: ...\n", []),
        "keyword-only static method": RuleParams(
            API, "class Example:\n    @staticmethod\n    def run(a: int, b: int) -> None: ...\n", ["3 keyword-only"]
        ),
        "keyword-only init method": RuleParams(
            API, "class Example:\n    def __init__(self, a: int, b: int) -> None: ...\n", ["2 keyword-only"]
        ),
        "keyword-only class method": RuleParams(
            API,
            ("class Example:\n    @classmethod\n    def run(cls, a: int, b: int) -> None: ...\n"),
            ["3 keyword-only"],
        ),
        "keyword-only self does not count": RuleParams(
            API,
            ("class Example:\n    def run(self, a, b, c): ...\n"),
            [],
        ),
        "keyword-only cls does not count": RuleParams(
            API,
            ("class Example:\n    @classmethod\n    def run(cls, a, b, c): ...\n"),
            [],
        ),
        "keyword-only async function": RuleParams(
            API,
            ("async def run(a: int, b: int) -> None: ...\n"),
            ["1 keyword-only"],
        ),
        "keyword-only special method": RuleParams(
            API, "class Example:\n    def __exit__(self, a: int, b: int) -> None: ...\n", []
        ),
        "keyword-only method of a class without a base class": RuleParams(
            API, "class Example:\n    def run(self, a: int, b: int) -> None: ...\n", ["2 keyword-only"]
        ),
        "keyword-only given": RuleParams(API, "def run(*, a: int, b: int) -> None: ...\n", []),
        "returns-tuple fixed": RuleParams(API, "def run() -> tuple[int, str]: ...\n", ["1 returns-tuple"]),
        "returns-tuple optional": RuleParams(API, "def run() -> tuple[int, str] | None: ...\n", ["1 returns-tuple"]),
        "returns-tuple optional any length": RuleParams(API, "def run() -> tuple[int, ...] | None: ...\n", []),
        "returns-tuple any length": RuleParams(API, "def run() -> tuple[int, ...]: ...\n", []),
        "returns-tuple list of tuples": RuleParams(API, "def run() -> list[tuple[int, str]]: ...\n", []),
        "dynamic-name getattr": RuleParams(API, 'getattr(item, f"name_{language}")\n', ["1 dynamic-name"]),
        "dynamic-name variable": RuleParams(API, "getattr(item, name)\n", []),
        "dynamic-name dict variable": RuleParams(
            API, 'def send():\n    context = {"name": 1}\n    run(**context)\n', ["3 dynamic-name"]
        ),
        "dynamic-name dict variable of another function": RuleParams(
            API, 'def create():\n    context = {"name": 1}\n\n\ndef send(context):\n    run(**context)\n', []
        ),
        "dynamic-name dict with built keys": RuleParams(
            API, 'def send():\n    context = {f"name_{language}": 1}\n    run(**context)\n', []
        ),
        "dynamic-name setattr": RuleParams(
            API,
            ('setattr(item, f"name_{language}", 1)\n'),
            ["1 dynamic-name"],
        ),
        "dynamic-name joined strings": RuleParams(
            API,
            ('getattr(item, "name_" + language)\n'),
            ["1 dynamic-name"],
        ),
        "dynamic-name annotated dict variable": RuleParams(
            API,
            ('context: dict[str, int] = {"name": 1}\nrun(**context)\n'),
            ["2 dynamic-name"],
        ),
        "dynamic-name dict call": RuleParams(
            API,
            ("context = dict(name=1)\nrun(**context)\n"),
            ["2 dynamic-name"],
        ),
        "dynamic-name dict of the module": RuleParams(
            API,
            ('CONTEXT = {"name": 1}\n\n\ndef send():\n    run(**CONTEXT)\n'),
            ["5 dynamic-name"],
        ),
        "dynamic-name argument with the name of a dict of the module": RuleParams(
            API,
            ('context = {"name": 1}\n\n\ndef send(context):\n    run(**context)\n'),
            [],
        ),
        "dynamic-name filled dict": RuleParams(
            API,
            ('def send():\n    context = {}\n    context["name"] = 1\n    run(**context)\n'),
            ["4 dynamic-name"],
        ),
        "dynamic-name filled dict with built keys": RuleParams(
            API,
            ('def send():\n    context = {}\n    context[f"name_{language}"] = 1\n    run(**context)\n'),
            [],
        ),
        "dynamic-name new key in an argument": RuleParams(
            API,
            ('def send(**kwargs):\n    kwargs["name"] = 1\n    run(**kwargs)\n'),
            [],
        ),
        "dynamic-name dict variable of an async function": RuleParams(
            API,
            ('async def send():\n    context = {"name": 1}\n    run(**context)\n'),
            ["3 dynamic-name"],
        ),
        "dynamic-name other function": RuleParams(API, 'run(item, f"name_{language}")\n', []),
        "query-string first parameter": RuleParams(API, 'url = f"{base}?name={name}"\n', ["1 query-string"]),
        "query-string next parameter": RuleParams(API, 'url = f"{base}&name={name}"\n', ["1 query-string"]),
        "query-string encoded": RuleParams(API, 'url = f"{base}?{urlencode(parameters)}"\n', []),
        "query-string fixed": RuleParams(API, 'url = f"{base}?name=1"\n', []),
        "query-string in a test": RuleParams(TEST, 'url = f"{base}?name={name}"\n', []),
        "blank-line-after-block missing": RuleParams(API, "if x:\n    run()\nstop()\n", ["2 blank-line-after-block"]),
        "blank-line-after-block before a comment": RuleParams(
            API, "if x:\n    run()\n# Example\nstop()\n", ["2 blank-line-after-block"]
        ),
        "blank-line-after-block nested": RuleParams(
            API, "for x in y:\n    if x:\n        run()\n    stop()\n", ["3 blank-line-after-block"]
        ),
        "blank-line-after-block in a test": RuleParams(
            TEST, "with x:\n    run()\nstop()\n", ["2 blank-line-after-block"]
        ),
        "blank-line-after-block for": RuleParams(
            API,
            ("for x in y:\n    run()\nstop()\n"),
            ["2 blank-line-after-block"],
        ),
        "blank-line-after-block while": RuleParams(
            API,
            ("while x:\n    run()\nstop()\n"),
            ["2 blank-line-after-block"],
        ),
        "blank-line-after-block try": RuleParams(
            API,
            ("try:\n    run()\nexcept ExampleError:\n    pass\nstop()\n"),
            ["4 blank-line-after-block"],
        ),
        "blank-line-after-block try with exception groups": RuleParams(
            API,
            ("try:\n    run()\nexcept* ExampleError:\n    pass\nstop()\n"),
            ["4 blank-line-after-block"],
        ),
        "blank-line-after-block match": RuleParams(
            API,
            ("match x:\n    case 1:\n        run()\nstop()\n"),
            ["3 blank-line-after-block"],
        ),
        "blank-line-after-block async for": RuleParams(
            API,
            ("async def run():\n    async for x in y:\n        first()\n    stop()\n"),
            ["3 blank-line-after-block"],
        ),
        "blank-line-after-block async with": RuleParams(
            API,
            ("async def run():\n    async with x:\n        first()\n    stop()\n"),
            ["3 blank-line-after-block"],
        ),
        "blank-line-after-block inside else": RuleParams(
            API,
            ("if x:\n    run()\nelse:\n    if y:\n        run()\n    stop()\n"),
            ["5 blank-line-after-block"],
        ),
        "blank-line-after-block inside finally": RuleParams(
            API,
            ("try:\n    run()\nfinally:\n    if y:\n        run()\n    stop()\n"),
            ["5 blank-line-after-block"],
        ),
        "blank-line-after-block after a comment in the block": RuleParams(
            API,
            ("if x:\n    run()\n    # Example\nstop()\n"),
            ["3 blank-line-after-block"],
        ),
        "blank-line-after-block given after a comment in the block": RuleParams(
            API,
            ("if x:\n    run()\n    # Example\n\nstop()\n"),
            [],
        ),
        "blank-line-after-block given": RuleParams(API, "if x:\n    run()\n\nstop()\n", []),
        "blank-line-after-block else": RuleParams(API, "if x:\n    run()\nelse:\n    stop()\n", []),
        "blank-line-after-block end of the outer block": RuleParams(
            API, "for x in y:\n    if x:\n        run()\n\nstop()\n", []
        ),
        "raise-builtin built-in": RuleParams(API, "raise ValueError(message)\n", ["1 raise-builtin"]),
        "raise-builtin custom": RuleParams(API, "raise ExampleError(message)\n", []),
        "raise-builtin abstract method": RuleParams(API, "raise NotImplementedError\n", []),
        "raise-builtin special method": RuleParams(
            API, "class Example:\n    def __getattr__(self, name):\n        raise AttributeError(name)\n", []
        ),
        "raise-builtin wrong error in a special method": RuleParams(
            API,
            "class Example:\n    def __getattr__(self, name):\n        raise ValueError(name)\n",
            ["3 raise-builtin"],
        ),
        "raise-builtin init method": RuleParams(
            API, "class Example:\n    def __init__(self):\n        raise KeyError(name)\n", ["3 raise-builtin"]
        ),
        "raise-builtin async special method": RuleParams(
            API,
            ("class Example:\n    async def __anext__(self):\n        raise StopAsyncIteration\n"),
            [],
        ),
        "raise-builtin raise again": RuleParams(API, "try:\n    run()\nexcept ExampleError:\n    raise\n", []),
        "raise-builtin protocol error in a normal function": RuleParams(
            API, "def run():\n    raise KeyError(name)\n", ["2 raise-builtin"]
        ),
        "module-docstring": RuleParams(API, '"""Example."""\n', ["1 module-docstring"]),
        "module-docstring in a migration": RuleParams(MIGRATION, '"""Example."""\n', ["1 module-docstring"]),
        "module-docstring string that is not first": RuleParams(API, 'x = 1\n"""Example."""\n', []),
        "has-errors-only alone": RuleParams(
            TEST, "def test_example():\n    assert response.has_errors\n", ["2 has-errors-only"]
        ),
        "has-errors-only with the error": RuleParams(
            TEST,
            'def test_example():\n    assert response.has_errors\n    assert response.error_message() == "x"\n',
            [],
        ),
        "has-errors-only is true": RuleParams(
            TEST, "def test_example():\n    assert response.has_errors is True\n", ["2 has-errors-only"]
        ),
        "has-errors-only is false": RuleParams(
            TEST, "def test_example():\n    assert response.has_errors is False\n", []
        ),
        "has-errors-only with the json errors": RuleParams(
            TEST, 'def test_example():\n    assert response.has_errors\n    assert response.json["errors"] == []\n', []
        ),
        "has-errors-only with the error in a variable": RuleParams(
            TEST,
            (
                "def test_example():\n"
                "    assert response.has_errors\n"
                "    message = response.error_message()\n"
                '    assert message == "x"\n'
            ),
            [],
        ),
        "has-errors-only with a loop over the errors": RuleParams(
            TEST,
            (
                "def test_example():\n"
                "    assert response.has_errors\n"
                "    for error in response.errors:\n"
                '        assert error["message"] == "x"\n'
            ),
            [],
        ),
        "has-errors-only with the error in an annotated variable": RuleParams(
            TEST,
            (
                "def test_example():\n"
                "    assert response.has_errors\n"
                "    message: str = response.error_message()\n"
                '    assert message == "x"\n'
            ),
            [],
        ),
        "has-errors-only with the errors in a comprehension": RuleParams(
            TEST,
            (
                "def test_example():\n"
                "    assert response.has_errors\n"
                '    assert [error["message"] for error in response.errors] == ["x"]\n'
            ),
            [],
        ),
        "has-errors-only with a loop over other items": RuleParams(
            TEST,
            (
                "def test_example():\n"
                "    assert response.has_errors\n"
                "    for item in response.items:\n"
                '        assert item["message"] == "x"\n'
            ),
            ["2 has-errors-only"],
        ),
        "has-errors-only in an async test": RuleParams(
            TEST,
            ("async def test_example():\n    assert response.has_errors\n"),
            ["2 has-errors-only"],
        ),
        "has-errors-only with the error of another response": RuleParams(
            TEST,
            'def test_example():\n    assert response.has_errors\n    assert other.error_message() == "x"\n',
            ["2 has-errors-only"],
        ),
        "has-errors-only with another assert": RuleParams(
            TEST,
            "def test_example():\n    assert response.has_errors\n    assert response.queries == []\n",
            ["2 has-errors-only"],
        ),
        "drf-validation-error in a service": RuleParams(
            SERVICE,
            "from rest_framework.exceptions import ValidationError\n\nraise ValidationError(message)\n",
            ["3 drf-validation-error"],
        ),
        "drf-validation-error in the api": RuleParams(
            API, "from rest_framework.exceptions import ValidationError\n\nraise ValidationError(message)\n", []
        ),
        "drf-validation-error through the module": RuleParams(
            SERVICE,
            "from rest_framework import serializers\n\nraise serializers.ValidationError(message)\n",
            ["3 drf-validation-error"],
        ),
        "drf-validation-error with another name": RuleParams(
            SERVICE,
            "from rest_framework.exceptions import ValidationError as DRFError\n\nraise DRFError(message)\n",
            ["3 drf-validation-error"],
        ),
        "drf-validation-error django error": RuleParams(
            SERVICE, "from django.core.exceptions import ValidationError\n\nraise ValidationError(message)\n", []
        ),
        "drf-validation-error other error of the module": RuleParams(
            SERVICE, "from rest_framework import exceptions\n\nraise exceptions.NotFound(message)\n", []
        ),
        "lock-joins in one chain": RuleParams(
            API, 'Unit.objects.select_for_update().select_related("x")\n', ["1 lock-joins"]
        ),
        "lock-joins through a variable": RuleParams(
            API, 'units = Unit.objects.select_related("x")\nunits.select_for_update()\n', ["2 lock-joins"]
        ),
        "lock-joins with of": RuleParams(API, 'Unit.objects.select_for_update(of=("self",)).select_related("x")\n', []),
        "lock-joins without a join": RuleParams(API, "Unit.objects.select_for_update()\n", []),
        "lock-joins join in a later statement": RuleParams(
            API, 'units = Unit.objects.select_for_update()\nunits = units.select_related("x")\n', ["2 lock-joins"]
        ),
        "lock-joins through a variable with an annotation": RuleParams(
            API, 'units: Units = Unit.objects.select_related("x")\nunits.select_for_update()\n', ["2 lock-joins"]
        ),
        "lock-joins through a variable of the module": RuleParams(
            API,
            'units = Unit.objects.select_related("x")\n\n\ndef lock():\n    units.select_for_update()\n',
            ["5 lock-joins"],
        ),
        "lock-joins through a variable of another function": RuleParams(
            API,
            (
                "def read():\n"
                '    units = Unit.objects.select_related("x")\n'
                "\n"
                "\n"
                "def lock(units):\n"
                "    units.select_for_update()\n"
            ),
            [],
        ),
        "lock-joins removed join": RuleParams(API, "Unit.objects.select_for_update().select_related(None)\n", []),
        "lock-joins join in another query": RuleParams(
            API, 'Unit.objects.select_for_update().filter(space__in=Space.objects.select_related("x"))\n', []
        ),
        "model-field-annotation plain field": RuleParams(
            MODEL, "class Example(Model):\n    name: str = CharField()\n", ["2 model-field-annotation"]
        ),
        "model-field-annotation array of a plain field": RuleParams(
            MODEL,
            "class Example(Model):\n    names: list[str] = ArrayField(CharField())\n",
            ["2 model-field-annotation"],
        ),
        "model-field-annotation array of hstore": RuleParams(
            MODEL, "class Example(Model):\n    items: list[Item] = ArrayField(HStoreField())\n", []
        ),
        "model-field-annotation many-to-many": RuleParams(
            MODEL, "class Example(Model):\n    units: Manager[Unit] = ManyToManyField(Unit)\n", []
        ),
        "model-field-annotation foreign key": RuleParams(
            MODEL, "class Example(Model):\n    unit: Unit = ForeignKey(Unit)\n", ["2 model-field-annotation"]
        ),
        "model-field-annotation not a field": RuleParams(
            MODEL, "class Example(Model):\n    objects: ClassVar[Manager] = LazyModelManager.new()\n    name: str\n", []
        ),
        "task-on-commit in a transaction": RuleParams(
            API, "with transaction.atomic():\n    task.delay()\n", ["2 task-on-commit"]
        ),
        "task-on-commit outside a transaction": RuleParams(API, "task.delay()\n", []),
        "task-on-commit in a signal": RuleParams(SIGNALS, "def receive():\n    task.delay()\n", ["2 task-on-commit"]),
        "task-on-commit after the commit in a signal": RuleParams(
            SIGNALS, "def receive():\n    transaction.on_commit(lambda: task.delay())\n", []
        ),
        "task-on-commit after the commit in a transaction": RuleParams(
            API, "with transaction.atomic():\n    transaction.on_commit(lambda: task.delay())\n", []
        ),
        "task-on-commit in a decorated function": RuleParams(
            API, "@transaction.atomic\ndef send():\n    task.apply_async()\n", ["3 task-on-commit"]
        ),
        "task-on-commit in a function inside a transaction": RuleParams(
            API, "with transaction.atomic():\n\n    def send():\n        task.delay()\n", []
        ),
        "task-on-commit in a lambda inside a transaction": RuleParams(
            API, "with transaction.atomic():\n    run(lambda: task.delay())\n", []
        ),
        "task-on-commit in a function for on_commit in a signal": RuleParams(
            SIGNALS, "def receive():\n    def send():\n        task.delay()\n\n    transaction.on_commit(send)\n", []
        ),
        "task-on-commit in another context manager": RuleParams(API, "with lock():\n    task.delay()\n", []),
        "exception-message returned": RuleParams(
            API, "try:\n    run()\nexcept Exception as error:\n    x = str(error)\n", ["4 exception-message"]
        ),
        "exception-message logged with a logger": RuleParams(
            API, 'try:\n    run()\nexcept Exception as error:\n    logger.exception(f"Failed: {error}")\n', []
        ),
        "exception-message logged to Sentry": RuleParams(
            API,
            "try:\n    run()\nexcept Exception as error:\n    SentryLogger.log_message(message, details=str(error))\n",
            [],
        ),
        "exception-message custom exception": RuleParams(
            API, "try:\n    run()\nexcept ExampleError as error:\n    x = str(error)\n", []
        ),
        "exception-message formatted": RuleParams(
            API, 'try:\n    run()\nexcept Exception as error:\n    x = f"Failed: {error}"\n', ["4 exception-message"]
        ),
        "exception-message arguments": RuleParams(
            API, "try:\n    run()\nexcept Exception as error:\n    x = error.args[0]\n", ["4 exception-message"]
        ),
        "exception-message in another exception": RuleParams(
            API, "try:\n    run()\nexcept Exception as error:\n    raise ExampleError(error)\n", ["4 exception-message"]
        ),
        "exception-message as the cause of another exception": RuleParams(
            API, "try:\n    run()\nexcept Exception as error:\n    raise ExampleError(message) from error\n", []
        ),
        "exception-message one of many exceptions": RuleParams(
            API,
            "try:\n    run()\nexcept (ExampleError, ValueError) as error:\n    x = str(error)\n",
            ["4 exception-message"],
        ),
        "exception-message third-party exception": RuleParams(
            API,
            ("import requests\n\ntry:\n    run()\nexcept requests.RequestException as error:\n    x = str(error)\n"),
            ["6 exception-message"],
        ),
        "exception-message imported third-party exception": RuleParams(
            API,
            (
                "from requests import RequestException\n"
                "\n"
                "try:\n"
                "    run()\n"
                "except RequestException as error:\n"
                "    x = str(error)\n"
            ),
            ["6 exception-message"],
        ),
        "exception-message imported project exception": RuleParams(
            API,
            (
                "from utils.example import ExampleError\n"
                "\n"
                "try:\n"
                "    run()\n"
                "except ExampleError as error:\n"
                "    x = str(error)\n"
            ),
            [],
        ),
        "exception-message django exception": RuleParams(
            API,
            (
                "from django.core.exceptions import ValidationError\n"
                "\n"
                "try:\n"
                "    run()\n"
                "except ValidationError as error:\n"
                "    x = str(error)\n"
            ),
            [],
        ),
        "exception-message database exception": RuleParams(
            API,
            (
                "from django.db import IntegrityError\n"
                "\n"
                "try:\n"
                "    run()\n"
                "except IntegrityError as error:\n"
                "    x = str(error)\n"
            ),
            ["6 exception-message"],
        ),
        "exception-message database exception through the module": RuleParams(
            API,
            "from django import db\n\ntry:\n    run()\nexcept db.IntegrityError as error:\n    x = str(error)\n",
            ["6 exception-message"],
        ),
        "exception-message other text": RuleParams(
            API, "try:\n    run()\nexcept Exception as error:\n    x = str(name)\n", []
        ),
        "exception-message logged with the logger of a class": RuleParams(
            API, 'try:\n    run()\nexcept Exception as error:\n    self.logger.info(f"Failed: {error}")\n', []
        ),
        "exception-message repr": RuleParams(
            API,
            ("try:\n    run()\nexcept Exception as error:\n    x = repr(error)\n"),
            ["4 exception-message"],
        ),
        "exception-message in a keyword argument of another exception": RuleParams(
            API,
            ("try:\n    run()\nexcept Exception as error:\n    raise ExampleError(detail=error)\n"),
            ["4 exception-message"],
        ),
        "exception-message in a dict": RuleParams(
            API,
            ('try:\n    run()\nexcept Exception as error:\n    x = Response({"detail": error})\n'),
            ["4 exception-message"],
        ),
        "exception-message with the % operator": RuleParams(
            API,
            ('try:\n    run()\nexcept Exception as error:\n    x = "%s" % error\n'),
            ["4 exception-message"],
        ),
        "exception-message with the % operator and a tuple": RuleParams(
            API,
            ('try:\n    run()\nexcept Exception as error:\n    x = "%s: %s" % (name, error)\n'),
            ["4 exception-message"],
        ),
        "exception-message with format": RuleParams(
            API,
            ('try:\n    run()\nexcept Exception as error:\n    x = "{}".format(error)\n'),
            ["4 exception-message"],
        ),
        "exception-message in a logged dict": RuleParams(
            API,
            ('try:\n    run()\nexcept Exception as error:\n    logger.info(message, extra={"error": error})\n'),
            [],
        ),
        "exception-message on the left of the % operator": RuleParams(
            API,
            ("try:\n    run()\nexcept Exception as error:\n    x = error % 2\n"),
            [],
        ),
        "exception-message in a service": RuleParams(
            SERVICE, "try:\n    run()\nexcept Exception as error:\n    x = str(error)\n", []
        ),
        "exception-message given to a function": RuleParams(
            API, "try:\n    run()\nexcept Exception as error:\n    log(error)\n", []
        ),
        "datetime-date method": RuleParams(API, "x = begins_at.date()\n", ["1 datetime-date"]),
        "datetime-date parsed string": RuleParams(API, 'x = datetime.strptime(text, "%Y").date()\n', []),
        "datetime-date parsed string with an offset": RuleParams(
            API, 'x = datetime.strptime(text, "%Y%z").date()\n', ["1 datetime-date"]
        ),
        "datetime-date result of another call": RuleParams(API, "x = local_datetime().date()\n", ["1 datetime-date"]),
        "datetime-date constructor": RuleParams(API, "x = datetime.date(2024, 1, 1)\n", []),
        "timedelta-seconds remainder": RuleParams(API, "x = duration.seconds\n", ["1 timedelta-seconds"]),
        "timedelta-seconds total": RuleParams(API, "x = duration.total_seconds()\n", []),
        "timedelta-seconds assigned": RuleParams(API, "duration.seconds = 1\n", []),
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
        "internals-banner missing": RuleParams(API, "def _run(): ...\n", ["1 internals-banner"]),
        "internals-banner public function below": RuleParams(
            API, "# Internals\n\n\ndef run(): ...\n", ["4 internals-banner"]
        ),
        "internals-banner public class below": RuleParams(
            API, "# Internals\n\n\nclass Example: ...\n", ["4 internals-banner"]
        ),
        "internals-banner public function above": RuleParams(API, "def run(): ...\n\n\n# Internals\n", []),
        "internals-banner above": RuleParams(API, "# Internals\n\n\ndef _run(): ...\n", []),
        "internals-banner private function above": RuleParams(
            API, "def _run(): ...\n\n\n# Internals\n", ["1 internals-banner"]
        ),
        "internals-banner decorated private function": RuleParams(API, "@receiver(signal)\ndef _run(): ...\n", []),
        "internals-banner private function that a class uses": RuleParams(
            API, "def _run(): ...\n\n\nclass Example:\n    value = _run()\n", []
        ),
        "internals-banner private function that a decorator uses": RuleParams(
            API, "def _run(): ...\n\n\n@decorator(_run)\ndef send(): ...\n", []
        ),
        "internals-banner private function that a class uses through a function": RuleParams(
            API,
            ("def _run(): ...\n\n\ndef _create():\n    return _run()\n\n\nclass Example:\n    value = _create()\n"),
            [],
        ),
        "internals-banner private function that a decorator function uses": RuleParams(
            API,
            "def _run(): ...\n\n\ndef decorate(function):\n    _run()\n\n\n@decorate\ndef send(): ...\n",
            [],
        ),
        "internals-banner private function of a function that is not called on load": RuleParams(
            API, 'def _run(): ...\n\n\ndef send():\n    _run()\n\n\nHANDLERS = {"a": send}\n', ["1 internals-banner"]
        ),
        "internals-banner private function that a script uses": RuleParams(
            API,
            ('def _run(): ...\n\n\ndef main():\n    _run()\n\n\nif __name__ == "__main__":\n    main()\n'),
            ["1 internals-banner"],
        ),
        "internals-banner private function that a function uses": RuleParams(
            API, "def _run(): ...\n\n\ndef send():\n    _run()\n", ["1 internals-banner"]
        ),
        "internals-banner private function that a lambda uses": RuleParams(
            API, "def _run(): ...\n\n\nsend = lambda: _run()\n", ["1 internals-banner"]
        ),
        "internals-banner in the test data commands": RuleParams(
            "backend/tilavarauspalvelu/management/commands/data_creation/example.py", "def _run(): ...\n", []
        ),
        "dependency-direction from the api": RuleParams(
            SERVICE, "from tilavarauspalvelu.api import example\n", ["1 dependency-direction"]
        ),
        "dependency-direction from the models": RuleParams(SERVICE, "from tilavarauspalvelu.models import Unit\n", []),
        "dependency-direction module import": RuleParams(
            SERVICE, "import tilavarauspalvelu.admin.example\n", ["1 dependency-direction"]
        ),
        "dependency-direction similar name": RuleParams(SERVICE, "import tilavarauspalvelu.api_example\n", []),
        "dependency-direction in the api": RuleParams(API, "from tilavarauspalvelu.api import example\n", []),
        "optimizer-queryset changed": RuleParams(
            API,
            "class Node(Base):\n    def optimize_x(queryset, optimizer):\n        return queryset.distinct()\n",
            ["3 optimizer-queryset"],
        ),
        "optimizer-queryset other variable": RuleParams(
            API,
            "class Node(Base):\n    def pre_optimization_hook(queryset, optimizer):\n"
            "        units = queryset.distinct()\n        return units\n",
            ["3 optimizer-queryset"],
        ),
        "optimizer-queryset annotated variable": RuleParams(
            API,
            "class Node(Base):\n    def pre_optimization_hook(queryset, optimizer):\n"
            "        units: Units = queryset.distinct()\n        return units\n",
            ["3 optimizer-queryset"],
        ),
        "optimizer-queryset same variable": RuleParams(
            API,
            "class Node(Base):\n    def pre_optimization_hook(queryset, optimizer):\n"
            "        queryset = queryset.distinct()\n        return queryset\n",
            ["3 optimizer-queryset"],
        ),
        "optimizer-queryset changed after the parent method": RuleParams(
            API,
            "class Node(Base):\n    def pre_optimization_hook(queryset, optimizer):\n"
            "        return super().pre_optimization_hook(queryset, optimizer).distinct()\n",
            ["3 optimizer-queryset"],
        ),
        "optimizer-queryset variable that is not returned": RuleParams(
            API,
            "class Node(Base):\n    def pre_optimization_hook(queryset, optimizer):\n"
            "        user_optimizer = optimizer.get_or_set_child_optimizer(name)\n        return queryset\n",
            [],
        ),
        "optimizer-queryset returned from the parent method": RuleParams(
            API,
            "class Node(Base):\n    def pre_optimization_hook(queryset, optimizer):\n"
            "        return super().pre_optimization_hook(queryset, optimizer)\n",
            [],
        ),
        "optimizer-queryset assigned from the parent method": RuleParams(
            API,
            "class Node(Base):\n    def pre_optimization_hook(queryset, optimizer):\n"
            "        queryset = super().pre_optimization_hook(queryset, optimizer)\n        return queryset\n",
            [],
        ),
        "optimizer-queryset changed in a conditional return": RuleParams(
            API,
            (
                "class Node(Base):\n"
                "    def optimize_x(queryset, optimizer):\n"
                "        return queryset.filter(a=1) if x else queryset\n"
            ),
            ["3 optimizer-queryset"],
        ),
        "optimizer-queryset unchanged in a conditional return": RuleParams(
            API,
            ("class Node(Base):\n    def optimize_x(queryset, optimizer):\n        return queryset if x else other\n"),
            [],
        ),
        "optimizer-queryset unchanged": RuleParams(
            API, "class Node(Base):\n    def optimize_x(queryset, optimizer):\n        return queryset\n", []
        ),
        "optimizer-queryset function inside the method": RuleParams(
            API,
            (
                "class Node(Base):\n"
                "    def optimize_x(queryset, optimizer):\n"
                "        def run():\n"
                "            return first()\n"
                "\n"
                "        return queryset\n"
            ),
            [],
        ),
        "optimizer-queryset function outside a class": RuleParams(API, "def optimize_x():\n    return run()\n", []),
        "optimizer-queryset other method": RuleParams(
            API, "class Node(Base):\n    def filter_queryset(queryset, info):\n        return queryset.distinct()\n", []
        ),
        "raises-match plain text": RuleParams(TEST, 'raises(Example, match="oo")\n', ["1 raises-match"]),
        "raises-match only the end": RuleParams(TEST, 'raises(Example, match="oo$")\n', ["1 raises-match"]),
        "raises-match only the start": RuleParams(TEST, 'raises(Example, match="^oo")\n', ["1 raises-match"]),
        "raises-match dollar sign in the message": RuleParams(
            TEST, 'raises(Example, match=r"^oo\\$")\n', ["1 raises-match"]
        ),
        "raises-match escape": RuleParams(TEST, 'raises(Example, match=re.escape("oo"))\n', ["1 raises-match"]),
        "raises-match full pattern": RuleParams(TEST, 'raises(Example, match=r"^oo \\d+$")\n', []),
        "raises-match full f-string": RuleParams(TEST, 'raises(Example, match=f"^oo {name}$")\n', []),
        "raises-match exact": RuleParams(TEST, 'raises(Example, match=exact("oo"))\n', []),
        "raises-match integrity error": RuleParams(TEST, 'raises(IntegrityError, match="oo")\n', []),
        "raises-match variable": RuleParams(
            TEST, 'message = "oo"\nraises(Example, match=message)\n', ["2 raises-match"]
        ),
        "raises-match variable of a function": RuleParams(
            TEST, 'def test_example():\n    message = "oo"\n    raises(Example, match=message)\n', ["3 raises-match"]
        ),
        "raises-match variable with exact": RuleParams(
            TEST, 'message = exact("oo")\nraises(Example, match=message)\n', []
        ),
        "raises-match partial f-string": RuleParams(TEST, 'raises(Example, match=f"{name} oo")\n', ["1 raises-match"]),
        "raises-match other argument": RuleParams(TEST, 'raises(Example, reason="oo")\n', []),
        "raises-match other variable": RuleParams(
            TEST, 'name = "oo"\nmessage = exact(name)\nraises(Example, match=message)\n', []
        ),
        "migration-reverse missing": RuleParams(MIGRATION, "RunPython(forward)\n", ["1 migration-reverse"]),
        "migration-reverse given": RuleParams(MIGRATION, "RunPython(forward, RunPython.noop)\n", []),
        "migration-reverse keyword": RuleParams(MIGRATION, "RunPython(forward, reverse_code=RunPython.noop)\n", []),
        "migration-reverse none": RuleParams(MIGRATION, "RunPython(forward, None)\n", ["1 migration-reverse"]),
        "migration-reverse none as a keyword": RuleParams(
            MIGRATION, "RunPython(forward, reverse_code=None)\n", ["1 migration-reverse"]
        ),
        "migration-import model": RuleParams(
            MIGRATION, "from tilavarauspalvelu.models import Unit\n", ["1 migration-import"]
        ),
        "migration-import enum": RuleParams(MIGRATION, "from tilavarauspalvelu.enums import Weekday\n", []),
        "migration-import enums module": RuleParams(MIGRATION, "from tilavarauspalvelu import enums\n", []),
        "migration-import models module": RuleParams(
            MIGRATION, "from tilavarauspalvelu import models\n", ["1 migration-import"]
        ),
        "migration-import similar name": RuleParams(
            MIGRATION, "from tilavarauspalvelu.enums_example import Weekday\n", ["1 migration-import"]
        ),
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


@pytest.mark.parametrize(
    "exception", ["AttributeError", "IndexError", "KeyError", "StopAsyncIteration", "StopIteration"]
)
def test_review_lint__raise_builtin__special_method(
    lint_source: Callable[..., subprocess.CompletedProcess[str]], exception: str
) -> None:
    source = f"class Example:\n    def __next__(self):\n        raise {exception}\n"
    result = lint_source(path=API, source=source)

    assert result.stdout == ""


@pytest.mark.parametrize(
    "call", ["SentryLogger.log_message", "logger.info", "logging.error", "sentry_sdk.capture_message"]
)
def test_review_lint__exception_message__logged(
    lint_source: Callable[..., subprocess.CompletedProcess[str]], call: str
) -> None:
    source = f"try:\n    run()\nexcept Exception as error:\n    {call}(str(error))\n"
    result = lint_source(path=API, source=source)

    assert result.stdout == ""


@pytest.mark.parametrize(
    "module",
    [
        "config.example",
        "django.core.exceptions",
        "graphene_django_extensions.errors",
        "graphql",
        "rest_framework.exceptions",
        "tilavarauspalvelu.example",
        "utils.example",
    ],
)
def test_review_lint__exception_message__trusted_package(
    lint_source: Callable[..., subprocess.CompletedProcess[str]], module: str
) -> None:
    source = f"from {module} import Error\n\ntry:\n    run()\nexcept Error as error:\n    x = str(error)\n"
    result = lint_source(path=API, source=source)

    assert result.stdout == ""


def test_review_lint__test_section__new_file(repository: Repository) -> None:
    repository.write(path=TEST, source="def test_a(): ...\n\n\ndef test_b(): ...\n")

    result = repository.lint()

    assert reported(result.stdout) == ["1 test-section"]


def test_review_lint__test_section__new_file_with_section(repository: Repository) -> None:
    repository.write(path=TEST, source="# ── Example ──\n\n\ndef test_a(): ...\n\n\ndef test_b(): ...\n")

    result = repository.lint()

    assert result.stdout == ""


def test_review_lint__test_section__moved_file(repository: Repository) -> None:
    source = "def test_a():\n    first()\n\n\ndef test_b():\n    second()\n"
    repository.write(path=TEST, source=source)
    repository.commit()
    repository.write(path="backend/tests/test_moved.py", source=source.replace("first", "third"))
    (repository.root / TEST).unlink()
    repository.git("add", "--all")

    result = repository.lint()

    assert result.stdout == ""


def test_review_lint__test_section__old_file(repository: Repository) -> None:
    repository.write(path=TEST, source="def test_a(): ...\n")
    repository.commit()
    repository.write(path=TEST, source="def test_a(): ...\n\n\ndef test_b(): ...\n")

    result = repository.lint()

    assert result.stdout == ""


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


# ── Hook ──


@pytest.fixture
def run_hook(repository: Repository) -> Callable[..., subprocess.CompletedProcess[str]]:
    def run(*, path: str, **tool_input: str) -> subprocess.CompletedProcess[str]:
        file_path = str(repository.root / path)
        stdin = json.dumps({"tool_input": {"file_path": file_path, **tool_input}})
        return repository.lint("--hook", stdin=stdin)

    return run


def test_review_lint__hook__edit(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.write(path=API, source="idx = 1\nerr = 2\n")

    result = run_hook(path=API, new_string="err = 2")

    assert result.stderr == (
        "review-lint found problems in the added lines:\n"
        f"{API}:2 [abbreviated-name] Write the name in full, such as `error`.\n"
    )
    assert result.returncode == 2


def test_review_lint__hook__edit_of_a_tracked_file(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.write(path=API, source="idx = 1\nerr = 2\n")
    repository.commit()
    repository.git("switch", "--create", "feature")
    repository.write(path=API, source="idx = 1\nerr = 2\nval = 3\ncnt = 4\n")

    result = run_hook(path=API, new_string="err = 2\nval = 3")

    assert reported(result.stderr) == ["3 abbreviated-name"]
    assert result.returncode == 2


def test_review_lint__hook__edit_of_a_repeated_text(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.write(path=API, source="idx = 1\nerr = 2\nidx = 1\n")

    result = run_hook(path=API, new_string="idx = 1")

    assert reported(result.stderr) == ["1 abbreviated-name", "3 abbreviated-name"]
    assert result.returncode == 2


def test_review_lint__hook__edit_that_ends_with_a_newline(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.write(path=API, source="idx = 1\nerr = 2\n")

    result = run_hook(path=API, new_string="idx = 1\n")

    assert reported(result.stderr) == ["1 abbreviated-name"]
    assert result.returncode == 2


def test_review_lint__hook__edit_with_text_that_is_not_in_the_file(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.write(path=API, source="idx = 1\nerr = 2\n")

    result = run_hook(path=API, new_string="err=2")

    assert reported(result.stderr) == ["1 abbreviated-name", "2 abbreviated-name"]
    assert result.returncode == 2


def test_review_lint__hook__write(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    source = "idx = 1\nerr = 2\n"
    repository.write(path=API, source=source)

    result = run_hook(path=API, content=source)

    assert reported(result.stderr) == ["1 abbreviated-name", "2 abbreviated-name"]
    assert result.returncode == 2


def test_review_lint__hook__deletion(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.write(path=API, source="idx = 1\n")

    result = run_hook(path=API, new_string="")

    assert result.stderr == ""
    assert result.returncode == 0


def test_review_lint__hook__file_outside_the_backend(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.write(path="scripts/example.py", source="idx = 1\n")

    result = run_hook(path="scripts/example.py", content="idx = 1\n")

    assert result.stderr == ""
    assert result.returncode == 0


def test_review_lint__hook__file_in_another_worktree(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.git("worktree", "add", "worktree")
    path = f"worktree/{API}"
    repository.write(path=path, source="idx = 1\n")

    result = run_hook(path=path, content="idx = 1\n")

    assert reported(result.stderr) == ["1 abbreviated-name"]
    assert result.returncode == 2


def test_review_lint__hook__file_in_another_repository(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    other = create_repository(repository.root / "other")
    other.write(path=API, source="idx = 1\n")

    result = run_hook(path=f"other/{API}", content="idx = 1\n")

    assert result.stderr == ""
    assert result.returncode == 0


def test_review_lint__hook__file_with_a_syntax_error(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.write(path=API, source="def run(:\n")

    result = run_hook(path=API, content="def run(:\n")

    message = "review-lint did not check these files, because they have a syntax error:"
    assert result.stderr == f"{message}\n{API}:1 invalid syntax\n"
    assert result.returncode == 1


def test_review_lint__hook__no_merge_base_does_not_block(
    repository: Repository, run_hook: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    repository.git("branch", "--move", "main", "other")
    repository.write(path=API, source="idx = 1\n")

    result = run_hook(path=API, content="idx = 1\n")

    message = "review-lint: found no merge base with origin/main or main. Give another base with --base.\n"
    assert result.stderr == message
    assert result.returncode == 0
