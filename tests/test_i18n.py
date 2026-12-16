import ast
import pathlib
import re
import string

import pytest

from core import i18n
from core.i18n import EN, set_language, tr
from core.models import KIND_LABELS

ROOT = pathlib.Path(__file__).resolve().parent.parent
CALL_RE = re.compile(r"\btr\(\s*((?:(?:\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')\s*)+)[,)]")


def source_strings() -> set[str]:
    found = set()
    for path in list((ROOT / "core").glob("*.py")) + list((ROOT / "ui").glob("*.py")):
        for match in CALL_RE.finditer(path.read_text(encoding="utf-8")):
            found.add(ast.literal_eval("(" + match.group(1) + ")"))
    return found


def list_labels() -> set[str]:
    pytest.importorskip("PySide6")
    from ui.settings_tab import LANGUAGES
    from ui.sync_tab import FILTERS, OUTPUT_MODES
    from ui.table_model import COLUMNS

    labels = set(KIND_LABELS.values()) | set(COLUMNS)
    labels |= {label for label, _ in OUTPUT_MODES + FILTERS}
    labels |= {label for label, value in LANGUAGES if value == "auto"}
    return labels


def placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_every_string_has_an_english_translation():
    missing = sorted((source_strings() | list_labels()) - EN.keys())
    assert not missing, missing


def test_translations_keep_the_same_placeholders():
    for source, translated in EN.items():
        assert placeholders(source) == placeholders(translated), source


def test_tr_switches_language_and_formats():
    try:
        set_language("en")
        assert tr("Fichiers trouvés : {count}", count=3) == "Files found: 3"
        set_language("fr")
        assert tr("Fichiers trouvés : {count}", count=3) == "Fichiers trouvés : 3"
        set_language("xx")
        assert i18n.current_language() == "fr"
    finally:
        set_language("fr")
