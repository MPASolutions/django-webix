from django_webix.views.generic.base import WebixFormView, WebixTemplateView
from django_webix.views.generic.create_update import WebixCreateView, WebixUpdateView
from django_webix.views.generic.delete import WebixDeleteView
from django_webix.views.generic.detail import WebixDetailView
from django_webix.views.generic.list import WebixListView, WebixTemplateListView
from django_webix.views.generic.wizard import (
    WebixWizardStep,
    WebixWizardSummaryStep,
    WebixWizardTemplateStep,
    WebixWizardView,
)

__all__ = [
    # model views
    "WebixCreateView",
    "WebixUpdateView",
    "WebixDetailView",
    "WebixListView",
    "WebixDeleteView",
    # template views
    "WebixTemplateView",
    "WebixTemplateListView",
    # form views
    "WebixFormView",
    # wizard
    "WebixWizardView",
    "WebixWizardStep",
    "WebixWizardTemplateStep",
    "WebixWizardSummaryStep",
]
