from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from tilavarauspalvelu.models import Equipment


@admin.register(Equipment)
class EquipmentAdmin(TranslationAdmin):
    # List
    list_display = [
        "name",
        "category",
        "is_archived",
    ]
    list_filter = ["is_archived", "category"]
