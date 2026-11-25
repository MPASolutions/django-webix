"""Behaviour of the views that ModelWebixAdmin generates, run through real requests on a dedicated site.

The project site registers no model of the test app, so this module mounts its own AdminWebixSite:
- Author: plain admin, generated form, history redirect of the base dispatch;
- Book: admin defining every optional hook, each one records its call in CALLS;
- Genre: distinct create/update forms, desktop and mobile.
"""

import pytest
from django.contrib.auth.models import Permission, User
from django.http import Http404, HttpResponse
from django.test import RequestFactory
from django.urls import include, path, reverse
from django_webix.contrib.admin import AdminWebixSite, ModelWebixAdmin
from django_webix.forms import WebixModelForm
from django_webix.views.generic.base import WebixUrlMixin
from tests.app_name.models import Author, Book, Genre

MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
)
CUSTOM_LIST_URL = "/custom/list/"

CALLS = []
STATE = {}


class GeneratedViewsSite(AdminWebixSite):
    urls_namespace = "dwgen"


site = GeneratedViewsSite(name="dwgen")


class AuthorAdmin(ModelWebixAdmin):
    list_display = ["name", "birth_year"]
    readonly_fields = ["bio"]
    label_width = 210
    label_align = "right"
    suggest_width = 330
    qxs_layers = []

    def get_extra_context(self, view=None, request=None):
        return {"extra_marker": "author-admin"}


class BookAdmin(ModelWebixAdmin):
    list_display = ["title", "author"]
    list_editable = ["title"]

    def dispatch(self, request, *args, view, **kwargs):
        CALLS.append(("dispatch", view))
        if STATE.get("raise_404"):
            raise Http404
        return super(type(view), view).dispatch(request, *args, **kwargs)

    def has_change_permission(self, view, request, obj=None):
        if STATE.get("deny_change"):
            return False
        return super().has_change_permission(view, request, obj)

    def get_container_id(self, view, request):
        CALLS.append(("get_container_id", view))
        return "gen-container"

    def get_url_create_kwargs(self, view):
        CALLS.append(("get_url_create_kwargs", view))
        return {}

    def get_url_create(self, view):
        CALLS.append(("get_url_create", view))
        return "/custom/create/"

    def get_url_update(self, view, obj=None):
        CALLS.append(("get_url_update", view, obj))
        return "/custom/update/"

    def get_url_delete(self, view, obj=None):
        CALLS.append(("get_url_delete", view, obj))
        return "/custom/delete/"

    def get_url_list(self, view):
        CALLS.append(("get_url_list", view))
        if STATE.get("no_list_url"):
            return None
        return CUSTOM_LIST_URL

    def get_success_url(self, view, next_step=None):
        CALLS.append(("get_success_url", view, next_step))
        return "/custom/success/"

    def response_valid(self, view, success_url=None, **kwargs):
        CALLS.append(("response_valid", view, success_url))
        return HttpResponse("valid:{}".format(success_url))

    def get_initial(self, view):
        CALLS.append(("get_initial", view))
        return {"title": "From admin"}

    def get_form_kwargs(self, view):
        CALLS.append(("get_form_kwargs", view))
        return super(type(view), view).get_form_kwargs()

    def get_form(self, view, form_class=None):
        CALLS.append(("get_form", view))
        return super(type(view), view).get_form(form_class)

    def pre_forms_valid(self, view, form, inlines, **kwargs):
        CALLS.append(("pre_forms_valid", view, form.cleaned_data["title"]))

    def post_form_save(self, view, form, inlines, **kwargs):
        CALLS.append(("post_form_save", view, view.object.pk))

    def inlines_save(self, view, inlines):
        CALLS.append(("inlines_save", view))
        return super(type(view), view).inlines_save(inlines)

    def post_forms_valid(self, view, form, inlines, **kwargs):
        CALLS.append(("post_forms_valid", view))

    def get_adjust_row_height(self, view, request):
        CALLS.append(("get_adjust_row_height", view))
        return True

    def get_actions(self, view):
        CALLS.append(("get_actions", view))
        return super(type(view), view).get_actions()

    def get_choices_filters(self, view, empty=False):
        CALLS.append(("get_choices_filters", view, empty))
        return {}

    def get_footer(self, view):
        CALLS.append(("get_footer", view))
        return {"title": 1}

    def _get_objects_datatable_values(self, view, qs):
        CALLS.append(("_get_objects_datatable_values", view))
        return list(qs.values("id", "title"))


class GenreForm(WebixModelForm):
    class Meta:
        model = Genre
        fields = ["name"]


class GenreCreateForm(GenreForm):
    pass


class GenreCreateMobileForm(GenreForm):
    pass


class GenreUpdateForm(GenreForm):
    pass


class GenreUpdateMobileForm(GenreForm):
    pass


class GenreAdmin(ModelWebixAdmin):
    list_display = [{"field_name": "name", "datalist_column": None}]
    form_create = GenreCreateForm
    form_create_mobile = GenreCreateMobileForm
    form_update = GenreUpdateForm
    form_update_mobile = GenreUpdateMobileForm
    add_form_template = "custom/genre_add.js"
    change_form_template = "custom/genre_change.js"
    delete_template = "custom/genre_delete.js"
    change_list_template = "custom/genre_list.js"


site.register(Author, AuthorAdmin)
site.register(Book, BookAdmin)
site.register(Genre, GenreAdmin)

urlpatterns = [path("", include("tests.urls")), path("dwgen/", site.urls)]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]


@pytest.fixture(autouse=True)
def _reset(settings):
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")
    CALLS.clear()
    STATE.clear()


@pytest.fixture
def superuser():
    return User.objects.create_superuser(username="gen_su", password="x", email="gen@x.it")


@pytest.fixture
def su_client(client, superuser):
    client.force_login(superuser)
    return client


@pytest.fixture
def author():
    return Author.objects.create(name="Primo Levi")


@pytest.fixture
def book(author):
    return Book.objects.create(title="La tregua", author=author, isbn="1")


def url(model, name, **kwargs):
    return reverse("dwgen:app_name.{}.{}".format(model, name), kwargs=kwargs or None)


def admin_of(model):
    return site._registry[(model, None)]


def view_instance(model, kind, request, **kwargs):
    view_class = getattr(admin_of(model), "get_{}_view".format(kind))()
    view = view_class()
    view.setup(request, **kwargs)
    return view


def request_for(user, path="/", user_agent="Mozilla/5.0"):
    request = RequestFactory().get(path, HTTP_USER_AGENT=user_agent)
    request.user = user
    from django_user_agents.utils import get_user_agent

    request.user_agent = get_user_agent(request)
    return request


def names(calls):
    return [c[0] for c in calls]


class TestPlainAdminViews:
    @pytest.mark.parametrize("name", ["list", "create", "update", "delete"])
    def test_view_renders_with_admin_context(self, su_client, author, name):
        kwargs = {} if name in ("list", "create") else {"pk": author.pk}
        response = su_client.get(url("author", name, **kwargs))
        assert response.status_code == 200
        assert response.context["urls_namespace"] == "dwgen"
        assert response.context["extra_marker"] == "author-admin"

    def test_generated_form_carries_the_admin_settings(self, su_client):
        form = su_client.get(url("author", "create")).context["form"]
        assert type(form).__name__ == "WebixAdminCreateUpdateForm"
        assert set(form.fields) == {"name", "birth_year", "bio", "photo"}
        assert form.readonly_fields == ["bio"]
        assert form.label_width == 210
        assert form.label_align == "right"
        assert form.suggest_width == 330
        assert form.qxs_layers == []

    def test_create_saves_and_goes_back_to_the_list(self, su_client):
        response = su_client.post(url("author", "create"), {"name": "Calvino", "bio": ""})
        assert response.status_code == 302
        assert response["Location"] == url("author", "list") + "?full_state"
        assert Author.objects.filter(name="Calvino").exists()

    def test_user_without_permissions_is_denied(self, client, author):
        client.force_login(User.objects.create_user(username="gen_reg", password="x"))
        assert client.get(url("author", "create")).status_code == 403
        assert client.get(url("author", "update", pk=author.pk)).status_code == 403

    def test_get_needs_view_permission_post_needs_add_permission(self, client):
        user = User.objects.create_user(username="gen_view", password="x")
        user.user_permissions.add(Permission.objects.get(codename="view_author"))
        client.force_login(user)
        assert client.get(url("author", "create")).status_code == 200
        assert client.post(url("author", "create"), {"name": "Calvino", "bio": ""}).status_code == 403
        user.user_permissions.add(Permission.objects.get(codename="add_author"))
        user = User.objects.get(pk=user.pk)
        client.force_login(user)
        assert client.post(url("author", "create"), {"name": "Calvino", "bio": ""}).status_code == 302

    def test_missing_object_is_404_without_history(self, su_client):
        assert su_client.get(url("author", "update", pk=999)).status_code == 404

    def test_missing_object_goes_back_to_the_list_with_history(self, su_client, settings):
        settings.WEBIX_HISTORY_ENABLE = True
        response = su_client.get(url("author", "update", pk=999))
        assert response.status_code == 302
        assert response["Location"] == url("author", "list")

    def test_missing_object_without_a_list_url_stays_404_with_history(self, su_client, settings, monkeypatch):
        settings.WEBIX_HISTORY_ENABLE = True
        monkeypatch.setattr(WebixUrlMixin, "get_url_list", lambda self: None)
        assert su_client.get(url("author", "update", pk=999)).status_code == 404

    def test_list_view_without_columns_has_no_fields(self, superuser, monkeypatch):
        monkeypatch.setattr(admin_of(Author), "list_display", [])
        view = view_instance(Author, "list", request_for(superuser))
        assert view.fields is None


class TestHookedAdminFormViews:
    def test_admin_dispatch_receives_the_view(self, su_client):
        su_client.get(url("book", "create"))
        dispatch = [c for c in CALLS if c[0] == "dispatch"]
        assert len(dispatch) == 1
        assert type(dispatch[0][1]).__name__ == "WebixAdminCreateView"

    def test_initial_comes_from_the_admin(self, su_client):
        form = su_client.get(url("book", "create")).context["form"]
        assert form.initial["title"] == "From admin"
        assert {"get_initial", "get_form_kwargs", "get_form"} <= set(names(CALLS))

    def test_valid_post_runs_the_admin_hooks_in_order(self, su_client, author):
        response = su_client.post(url("book", "create"), {"title": "Se questo", "author": author.pk, "isbn": "2"})
        assert response.content == b"valid:/custom/success/"
        saved = Book.objects.get(isbn="2")
        hooks = [
            c
            for c in CALLS
            if c[0] in ("pre_forms_valid", "post_form_save", "inlines_save", "post_forms_valid", "response_valid")
        ]
        assert names(hooks) == [
            "pre_forms_valid",
            "post_form_save",
            "inlines_save",
            "post_forms_valid",
            "response_valid",
        ]
        assert hooks[0][2] == "Se questo"
        assert hooks[1][2] == saved.pk
        assert hooks[4][2] == "/custom/success/"

    def test_change_permission_follows_the_admin(self, su_client, book):
        data = {"title": "La tregua", "author": book.author_id, "isbn": "1"}
        STATE["deny_change"] = True
        assert su_client.get(url("book", "update", pk=book.pk)).status_code == 200
        assert su_client.post(url("book", "update", pk=book.pk), data).status_code == 403
        STATE["deny_change"] = False
        assert su_client.post(url("book", "update", pk=book.pk), data).content == b"valid:/custom/success/"

    def test_admin_dispatch_404_is_404_without_history(self, su_client, book):
        STATE["raise_404"] = True
        assert su_client.get(url("book", "update", pk=book.pk)).status_code == 404

    def test_admin_dispatch_404_goes_to_the_admin_list_url_with_history(self, su_client, book, settings):
        settings.WEBIX_HISTORY_ENABLE = True
        STATE["raise_404"] = True
        response = su_client.get(url("book", "update", pk=book.pk))
        assert response.status_code == 302
        assert response["Location"] == CUSTOM_LIST_URL

    def test_admin_dispatch_404_without_a_list_url_stays_404_with_history(self, su_client, book, settings):
        settings.WEBIX_HISTORY_ENABLE = True
        STATE["raise_404"] = True
        STATE["no_list_url"] = True
        assert su_client.get(url("book", "update", pk=book.pk)).status_code == 404

    def test_url_hooks_receive_the_view(self, superuser, book):
        view = view_instance(Book, "change", request_for(superuser), pk=book.pk)
        assert view.get_container_id(view.request) == "gen-container"
        assert view.get_url_create_kwargs() == {}
        assert view.get_url_create() == "/custom/create/"
        assert view.get_url_update(obj=book) == "/custom/update/"
        assert view.get_url_delete(obj=book) == "/custom/delete/"
        assert view.get_url_list() == CUSTOM_LIST_URL
        assert view.get_success_url(next_step="_continue") == "/custom/success/"
        assert all(c[1] is view for c in CALLS)
        assert ("get_url_update", view, book) in CALLS
        assert ("get_success_url", view, "_continue") in CALLS


class TestHookedAdminListView:
    def test_list_page_uses_the_admin_hooks(self, su_client, book):
        response = su_client.get(url("book", "list"))
        assert response.status_code == 200
        assert {"dispatch", "get_adjust_row_height", "get_actions", "get_choices_filters"} <= set(names(CALLS))

    def test_footer_comes_from_the_admin(self, su_client, book):
        response = su_client.get(
            url("book", "list"), {"json": "1", "only_footer": "1"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )
        assert response.json() == {"footer": {"title": 1}}
        assert "get_footer" in names(CALLS)

    def test_list_data_comes_from_the_admin(self, su_client, book):
        response = su_client.get(url("book", "list"), {"json": "1"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        assert response.json()["data"] == [{"id": book.pk, "title": "La tregua"}]
        assert "_get_objects_datatable_values" in names(CALLS)

    def test_editable_fields_come_from_the_admin(self, superuser):
        view = view_instance(Book, "list", request_for(superuser))
        assert view.get_fields_editable() == ["title"]
        assert view.fields_editable == ["title"]

    def test_choices_filters_pass_empty_to_the_admin(self, superuser):
        view = view_instance(Book, "list", request_for(superuser))
        view.get_choices_filters(empty=True)
        assert ("get_choices_filters", view, True) in CALLS


class TestFormsAndTemplatesPerView:
    @pytest.mark.parametrize(
        "kind,user_agent,expected",
        [
            ("add", "Mozilla/5.0", GenreCreateForm),
            ("add", MOBILE_UA, GenreCreateMobileForm),
            ("change", "Mozilla/5.0", GenreUpdateForm),
            ("change", MOBILE_UA, GenreUpdateMobileForm),
        ],
    )
    def test_form_class_follows_view_and_device(self, superuser, kind, user_agent, expected):
        genre = Genre.objects.create(name="Romanzo")
        kwargs = {"pk": genre.pk} if kind == "change" else {}
        view = view_instance(Genre, kind, request_for(superuser, user_agent=user_agent), **kwargs)
        assert view.get_form_class() is expected

    @pytest.mark.parametrize(
        "kind,template",
        [
            ("add", "custom/genre_add.js"),
            ("change", "custom/genre_change.js"),
            ("delete", "custom/genre_delete.js"),
            ("list", "custom/genre_list.js"),
        ],
    )
    def test_custom_templates(self, kind, template):
        assert getattr(admin_of(Genre), "get_{}_view".format(kind))().template_name == template

    def test_list_display_given_as_dicts_is_kept(self, superuser):
        view = view_instance(Genre, "list", request_for(superuser))
        assert view.fields == [{"field_name": "name", "datalist_column": None}]
