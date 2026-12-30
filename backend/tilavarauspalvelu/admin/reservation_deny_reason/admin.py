from adminsortable2.admin import SortableAdminMixin
from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from tilavarauspalvelu.models import ReservationDenyReason


@admin.register(ReservationDenyReason)
class ReservationDenyReasonAdmin(SortableAdminMixin, TranslationAdmin):
    # List
    list_display = [
        "rank",
        "reason",
        "is_archived",
    ]
    list_filter = ["is_archived"]
    ordering = ["rank"]
