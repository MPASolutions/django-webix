"""Coverage push for views/generic/decorators.

Targets:
- action_config validation errors (invalid response_type, bad template_view, bad form_view)
- maximum_count exceeded → 400
- template_view + POST → renders template
- dynamic + POST → renders dynamic form view
- form + POST + invalid form → 400 with errors
- form + POST + valid form → calls underlying func
- DynamicTemplateFormView.get_context_data adds queryset and parent_view
"""

import json

import pytest
from django import forms
from django.contrib.auth.models import AnonymousUser
from django.http import JsonResponse
from django_webix.views import WebixFormView, WebixTemplateView
from django_webix.views.generic.decorators import DynamicTemplateFormView, action_config
from model_bakery import baker
from tests.app_name.models import Book
from tests.app_name.views import BookListView


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


def _bound_view(request, user=None):
    v = BookListView()
    v.request = request
    v.request.user = user or AnonymousUser()
    return v


class _SimpleForm(forms.Form):
    foo = forms.CharField(required=True)

    def __init__(self, *args, **kwargs):
        kwargs.pop("request", None)
        kwargs.pop("queryset", None)
        super().__init__(*args, **kwargs)


class _SimpleTemplateView(WebixTemplateView):
    template_name = "django_webix/sender/sender.js"


class TestActionConfigValidation:
    def test_invalid_response_type_raises(self):
        with pytest.raises(Exception, match="No valid response_type"):
            action_config(action_key="x", response_type="invalid")(lambda s, r, q: None)

    def test_bad_template_view_raises(self):
        class NotATemplateView:
            pass

        with pytest.raises(Exception, match="No valid template_view"):
            action_config(action_key="x", response_type="json", template_view=NotATemplateView)(lambda s, r, q: None)

    def test_bad_form_view_raises(self):
        class NotAFormView:
            pass

        with pytest.raises(Exception, match="No valid form_view"):
            action_config(action_key="x", response_type="json", form_view=NotAFormView)(lambda s, r, q: None)

    def test_allowed_permissions_default_empty(self):
        wrapped = action_config(action_key="x", response_type="json")(lambda s, r, q: None)
        assert wrapped.allowed_permissions == []


@pytest.mark.django_db
class TestMaximumCount:
    def test_exceeds_maximum_count_returns_400(self, author, rf):
        baker.make("app_name.Book", author=author, _quantity=5, isbn=baker.seq("mc-"))

        @action_config(action_key="mc_test", response_type="json", maximum_count=2)
        def my_action(self, request, qs):
            return JsonResponse({"ok": True})

        request = rf.post("/")
        request.user = AnonymousUser()
        view = _bound_view(request)
        response = my_action(view, request, Book.objects.all())
        assert response.status_code == 400
        body = json.loads(response.content)
        assert body["status"] is False
        assert len(body["errors"]) >= 1

    def test_under_maximum_count_passes(self, author, rf):
        baker.make("app_name.Book", author=author, _quantity=2, isbn=baker.seq("mc2-"))

        @action_config(action_key="mc_pass", response_type="json", maximum_count=5)
        def my_action(self, request, qs):
            return JsonResponse({"ok": True})

        request = rf.post("/")
        request.user = AnonymousUser()
        view = _bound_view(request)
        response = my_action(view, request, Book.objects.all())
        assert response.status_code == 200


@pytest.mark.django_db
class TestFormPostBranch:
    def test_invalid_form_returns_400(self, author, rf):
        baker.make("app_name.Book", author=author, isbn="fp-1")

        @action_config(action_key="fp_inv", response_type="json", form=_SimpleForm)
        def my_action(self, request, qs, form):
            return JsonResponse({"ok": True})

        # Empty params → form invalid (foo required)
        request = rf.post("/", {"params": "{}"})
        request.user = AnonymousUser()
        view = _bound_view(request)
        response = my_action(view, request, Book.objects.all())
        assert response.status_code == 400
        body = json.loads(response.content)
        assert "errors" in body

    def test_invalid_json_params_falls_back_to_empty(self, author, rf):
        baker.make("app_name.Book", author=author, isbn="fp-2")

        @action_config(action_key="fp_badjson", response_type="json", form=_SimpleForm)
        def my_action(self, request, qs, form):
            return JsonResponse({"ok": True})

        request = rf.post("/", {"params": "{not json"})
        request.user = AnonymousUser()
        view = _bound_view(request)
        response = my_action(view, request, Book.objects.all())
        # Empty params → form still invalid (foo required)
        assert response.status_code == 400

    def test_valid_form_calls_underlying_function(self, author, rf):
        baker.make("app_name.Book", author=author, isbn="fp-3")

        @action_config(action_key="fp_valid", response_type="json", form=_SimpleForm)
        def my_action(self, request, qs, form):
            return JsonResponse({"value": form.cleaned_data["foo"]})

        request = rf.post("/", {"params": json.dumps({"foo": "barval"})})
        request.user = AnonymousUser()
        view = _bound_view(request)
        response = my_action(view, request, Book.objects.all())
        assert response.status_code == 200
        assert json.loads(response.content)["value"] == "barval"


@pytest.mark.django_db
class TestTemplateViewBranch:
    def test_template_view_post_renders(self, author, rf):
        baker.make("app_name.Book", author=author, isbn="tv-1")

        @action_config(action_key="tv_test", response_type="script", template_view=_SimpleTemplateView)
        def my_action(self, request, qs):
            return JsonResponse({"ok": True})

        request = rf.post("/", {"template_view": "1"})
        request.user = AnonymousUser()
        view = _bound_view(request)
        response = my_action(view, request, Book.objects.all())
        # Renders the template view → 200
        assert response.status_code == 200


class TestDynamicTemplateFormView:
    def test_class_inherits_webix_form_view(self):
        # DynamicTemplateFormView extends WebixFormView; verify import
        assert issubclass(DynamicTemplateFormView, WebixFormView)


@pytest.mark.django_db
class TestDynamicBranch:
    def _render(self, rf, author, all_value):
        baker.make("app_name.Book", author=author, isbn="dy-1")

        @action_config(action_key="dy_test", response_type="json", dynamic=True, form=_SimpleForm)
        def my_action(self, request, qs, form):
            return JsonResponse({"ok": True})

        request = rf.post("/mymodel/list", {"dynamic": "true", "all": all_value})
        request.user = AnonymousUser()
        view = _bound_view(request)
        response = my_action(view, request, Book.objects.all())
        response.render()
        return response

    def test_all_is_written_as_javascript_boolean(self, author, rf):
        response = self._render(rf, author, "true")
        assert response.status_code == 200
        assert response.context_data["all"] is True
        assert b"'.split(','),\n                                    true," in response.content

    def test_all_does_not_inject_code(self, author, rf):
        response = self._render(rf, author, "alert(document.domain)")
        assert b"alert(document.domain)" not in response.content
        assert response.context_data["all"] is False
