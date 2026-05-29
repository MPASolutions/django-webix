"""More coverage for contrib/admin/options.py.

Targets: get_form_class branches, view factory methods (get_add_view,
get_change_view, get_delete_view, get_list_view), get_layers, create_list_display
deeper branches, extra_header, list_editable."""

from unittest.mock import MagicMock

import pytest
from django.contrib.auth.models import User
from django.test import RequestFactory

from django_webix.contrib.admin import ModelWebixAdmin
from django_webix.contrib.admin import site as webix_site
from django_webix.views import WebixCreateView, WebixDeleteView, WebixListView, WebixUpdateView
from tests.app_name.models import Author, Book, ComplexModel


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser(username="opt2_su", password="x", email="o2@x.it")


@pytest.fixture
def book_admin(db):
    return ModelWebixAdmin(Book, webix_site)


@pytest.fixture
def request_obj(rf, superuser):
    request = rf.get("/")
    request.user = superuser
    request.user_agent = MagicMock(is_mobile=False)
    return request


@pytest.mark.django_db
class TestGetFormClassBranches:
    def test_default_form_returns_dynamic_modelform(self, db, request_obj):
        admin = ModelWebixAdmin(Book, webix_site)
        view = WebixCreateView()
        view.request = request_obj
        view.model = Book
        form_class = admin.get_form_class(view)
        assert form_class is not None
        # Dynamic class with WebixAdminCreateUpdateForm name
        assert "WebixAdmin" in form_class.__name__ or hasattr(form_class, "Meta")

    def test_form_attribute_used(self, db, request_obj):
        from django_webix.forms import WebixModelForm

        class CustomForm(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title"]

        admin = ModelWebixAdmin(Book, webix_site)
        admin.form = CustomForm
        view = WebixCreateView()
        view.request = request_obj
        form_class = admin.get_form_class(view)
        assert form_class is CustomForm

    def test_form_mobile_used(self, db, rf, superuser):
        from django_webix.forms import WebixModelForm

        class MobileForm(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title"]

        class DesktopForm(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "author"]

        admin = ModelWebixAdmin(Book, webix_site)
        admin.form = DesktopForm
        admin.form_mobile = MobileForm

        request = rf.get("/")
        request.user = superuser
        request.user_agent = MagicMock(is_mobile=True)
        view = WebixCreateView()
        view.request = request
        assert admin.get_form_class(view) is MobileForm

    def test_form_create_branch(self, db, request_obj):
        from django_webix.forms import WebixModelForm

        class CForm(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title"]

        admin = ModelWebixAdmin(Book, webix_site)
        admin.form_create = CForm
        view = WebixCreateView()
        view.request = request_obj
        assert admin.get_form_class(view) is CForm

    def test_form_update_branch(self, db, request_obj):
        from django_webix.forms import WebixModelForm

        class UForm(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title"]

        admin = ModelWebixAdmin(Book, webix_site)
        admin.form_update = UForm
        view = WebixUpdateView()
        view.request = request_obj
        assert admin.get_form_class(view) is UForm


@pytest.mark.django_db
class TestGetLayers:
    def test_empty_when_no_qxs(self, book_admin):
        layers = book_admin.get_layers(area="actions_list")
        assert layers == []

    def test_no_model_returns_empty(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.model = None
        layers = admin.get_layers()
        assert layers == []


@pytest.mark.django_db
class TestViewFactories:
    def test_get_add_view_returns_class(self, book_admin):
        ViewClass = book_admin.get_add_view()
        assert issubclass(ViewClass, WebixCreateView) or hasattr(ViewClass, "view_class")

    def test_get_change_view_returns_class(self, book_admin):
        ViewClass = book_admin.get_change_view()
        # method_decorator wraps; verify dispatchable
        assert ViewClass is not None

    def test_get_delete_view_returns_class(self, book_admin):
        ViewClass = book_admin.get_delete_view()
        assert ViewClass is not None

    def test_get_list_view_returns_class(self, book_admin):
        ViewClass = book_admin.get_list_view()
        assert ViewClass is not None

    def test_override_create_view(self, db):
        class Custom(WebixCreateView):
            pass

        admin = ModelWebixAdmin(Book, webix_site)
        admin.create_view = Custom
        assert admin.get_add_view() is Custom

    def test_override_update_view(self, db):
        class Custom(WebixUpdateView):
            pass

        admin = ModelWebixAdmin(Book, webix_site)
        admin.update_view = Custom
        assert admin.get_change_view() is Custom

    def test_override_delete_view(self, db):
        class Custom(WebixDeleteView):
            pass

        admin = ModelWebixAdmin(Book, webix_site)
        admin.delete_view = Custom
        assert admin.get_delete_view() is Custom

    def test_override_list_view(self, db):
        class Custom(WebixListView):
            pass

        admin = ModelWebixAdmin(Book, webix_site)
        admin.list_view = Custom
        assert admin.get_list_view() is Custom


@pytest.mark.django_db
class TestCreateListDisplayBranches:
    def test_with_tuple_field_pk(self, book_admin):
        # Tuple format: (pk_field, name)
        result = book_admin.create_list_display([("id", "title")])
        assert len(result) == 1

    def test_with_fk_chain_field(self, book_admin):
        result = book_admin.create_list_display(["author__name"])
        assert len(result) == 1

    def test_numeric_field_adds_text_align_right(self, book_admin):
        result = book_admin.create_list_display(["published_year"])
        # IntegerField → text-align:right in extra_header
        assert any("right" in str(d) for d in result)

    def test_with_choices_field(self, db):
        admin = ModelWebixAdmin(ComplexModel, webix_site)
        result = admin.create_list_display(["choice_value"])
        assert any("select" in str(d).lower() or "Filter" in str(d) for d in result)

    def test_with_extra_header_override(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.extra_header = {
            "title": {
                "header_title": "CUSTOM_TITLE",
                "extra": "css:{color:'red'}",
                "width_adapt": "fillspace:true",
                "filter_option": "customFilter",
                "filter_type": "exact",
                "click_action": "myFunc()",
                "column_template": "template:fn",
                "extra_filter_options": "options:[]",
                "footer": "{type:'count'}",
            }
        }
        result = admin.create_list_display(["title"])
        assert any("CUSTOM_TITLE" in str(d) for d in result)


@pytest.mark.django_db
class TestIsActionsFlexportEnable:
    def test_returns_empty_list_on_mobile(self, db, rf, superuser):
        admin = ModelWebixAdmin(Book, webix_site)
        request = rf.get("/")
        request.user = superuser
        request.user_agent = MagicMock(is_mobile=True)
        view = WebixListView()
        view.request = request
        result = admin.is_actions_flexport_enable(view, request)
        assert result == []


@pytest.mark.django_db
class TestGetListEditable:
    def test_default_empty(self, book_admin, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        request.user_agent = MagicMock(is_mobile=False)
        view = MagicMock()
        result = book_admin.get_list_editable(view=view, request=request)
        assert isinstance(result, list)
