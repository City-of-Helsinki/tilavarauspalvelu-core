from adminsortable2.admin import SortableAdminMixin
from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from tilavarauspalvelu.models import ReservationUnitType


@admin.register(ReservationUnitType)
class ReservationUnitTypeAdmin(SortableAdminMixin, TranslationAdmin):
    # List
    list_display = [
        "rank",
        "name",
        "is_archived",
    ]
    list_filter = ["is_archived"]
    ordering = ["rank"]
