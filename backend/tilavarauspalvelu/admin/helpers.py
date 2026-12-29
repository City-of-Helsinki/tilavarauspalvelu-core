from typing import TYPE_CHECKING

from django.contrib import admin
from django_prose_editor.widgets import AdminProseEditorWidget
from js_asset import Media

if TYPE_CHECKING:
    from django.db import models
    from django.http import HttpRequest
    from django.urls import URLPattern


_PROSE_EDITOR_CONFIG = {
    "extensions": {
        "Bold": True,
        "Italic": True,
        "Underline": True,
        "Heading": {"levels": [1, 2, 3, 4, 5, 6]},
        "BulletList": True,
        "OrderedList": True,
        "ListItem": True,
        "CodeBlock": True,
        "HardBreak": True,
        "Link": {"enableTarget": True, "protocols": ["http", "https", "mailto"]},
        "TextAlign": {"types": ["paragraph", "heading"]},
        "History": True,
        "NoSpellCheck": False,
        "Menu": {
            "groups": [
                {"group": "history"},
                {"group": "blockType -lists", "type": "dropdown", "minItems": 2},
                {"group": "marks"},
                {"group": "link"},
                {"group": "textAlign"},
                {"group": "lists"},
            ],
        },
    },
}


class VaraamoAdminProseEditorWidget(AdminProseEditorWidget):
    @property
    def media(self) -> Media:
        return super().media + Media(
            css={"all": ["tilavarauspalvelu/admin/prose_editor.css"]},
            js=["tilavarauspalvelu/admin/prose_editor_i18n.js"],
        )


def prose_editor_widget() -> AdminProseEditorWidget:
    return VaraamoAdminProseEditorWidget(config=_PROSE_EDITOR_CONFIG, preset="configurable")


class ImmutableModelAdmin(admin.ModelAdmin):
    """Base class for admin.ModelAdmin classes that should not allow adding, changing or deleting objects."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
        return False

    def get_urls(self) -> list[URLPattern]:
        urls = super().get_urls()
        urls.pop(1)  # Remove the /add/ view URL
        urls.pop(2)  # Remove the /delete/ view URL
        return urls
