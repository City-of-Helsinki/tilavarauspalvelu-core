from typing import TYPE_CHECKING

from admin_extra_buttons.decorators import button
from admin_extra_buttons.mixins import ExtraButtonsMixin
from django.contrib import admin
from django.forms import ModelForm
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TranslationAdmin
from tinymce.widgets import TinyMCE

from tilavarauspalvelu.admin.log_entry.mixins import TVPAuditlogHistoryAdminMixin
from tilavarauspalvelu.models import TermsOfUse

if TYPE_CHECKING:
    from django.http import HttpRequest


__all__ = [
    "TermsOfUseAdmin",
]


class TermsOfUseAdminForm(ModelForm):
    class Meta:
        model = TermsOfUse
        fields = [
            "id",
            "name",
            "text",
            "terms_type",
            "is_archived",
        ]
        widgets = {"text": TinyMCE()}


@admin.register(TermsOfUse)
class TermsOfUseAdmin(TVPAuditlogHistoryAdminMixin, ExtraButtonsMixin, TranslationAdmin):
    # List
    list_display = [
        "id",
        "name",
        "terms_type",
        "is_archived",
    ]
    list_filter = ["terms_type", "is_archived"]

    # Form
    form = TermsOfUseAdminForm

    @button(label=_("Show PDF"), change_form=True, visible=lambda self: self.original.id == "booking")
    def show_pdf(self, request: "HttpRequest") -> HttpResponseRedirect:  # noqa: UP037
        url = reverse("terms_of_use_pdf") + "?as_attachment=False"
        return HttpResponseRedirect(url)
