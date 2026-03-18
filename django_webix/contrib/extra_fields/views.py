from typing import TYPE_CHECKING

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django_webix.contrib.extra_fields.models import ModelField
from django_webix.views import WebixDetailView as DetailView

if TYPE_CHECKING:
    from django.http import HttpRequest


@method_decorator(login_required, name="dispatch")
class ModelFieldConfigView(DetailView):
    model = ModelField
    template_name = "blank.html"

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        json_response = {
            "widget": self.object.field_type,
            "locked": self.object.locked,
            "options": list(
                {"id": i["value"], "value": i["key"]} for i in self.object.modelfieldchoice_set.values("key", "value")
            ),
        }
        return JsonResponse(json_response, safe=False)
