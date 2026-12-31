import shutil
from typing import TYPE_CHECKING

import pytest

from config.hooks import translations_done

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django import Settings


@pytest.mark.slow
def test_translations_done__new_text_without_translation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The command writes to the translation files, and other tests read them at the same time.
    for name in ["config", "locale", "templates", "tilavarauspalvelu", "utils"]:
        shutil.copytree(translations_done.BASE_PATH / name, tmp_path / name)

    new_file = tmp_path / "tilavarauspalvelu" / "new_text.py"
    new_file.write_text('from django.utils.translation import gettext\n\ngettext("Text without a translation")\n')

    monkeypatch.setattr(translations_done, "BASE_PATH", tmp_path)
    settings.LOCALE_PATHS = [tmp_path / "locale"]

    assert translations_done.main() == 1

    output = capsys.readouterr().out
    assert "\n  Text without a translation\n    ↳ Empty: fi\n    ↳ New: fi\n" in output
