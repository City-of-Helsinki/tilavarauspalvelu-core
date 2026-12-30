from django.contrib import admin

from tilavarauspalvelu.models import AgeGroup


@admin.register(AgeGroup)
class AgeGroupAdmin(admin.ModelAdmin):
    # List
    list_display = [
        "__str__",
        "is_archived",
    ]
    list_filter = ["is_archived"]
