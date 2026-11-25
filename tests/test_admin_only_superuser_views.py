"""`only_superuser_views` closes every view of the admin to the users that are not superusers.

The module mounts its own AdminWebixSite:
- Author: admin with `only_superuser_views` and an extra URL in `get_urls`;
- Book: admin with `only_superuser_views` and a custom create view;
- Genre: admin with `only_superuser` only, that hides the menu entry and leaves the views to the Django permissions;
- ModelField: the admin of the package, that sets `only_superuser_views`.
"""

import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse
from django.urls import include, path, reverse
from django.views import View
from django_webix.contrib.admin import AdminWebixSite, ModelWebixAdmin, site as webix_site
from django_webix.contrib.extra_fields.dwadmin import ModelFieldAdmin
from django_webix.contrib.extra_fields.models import ModelField
from django_webix.views.generic.actions import multiple_delete_action
from tests.app_name.models import Author, Book, Genre


class OnlySuperuserSite(AdminWebixSite):
    """Site of this module, with its own namespace."""

    urls_namespace = "dwsuper"


site = OnlySuperuserSite(name="dwsuper")


class ExtraView(View):
    """Plain view, it does not check any permission."""

    def get(self, request, *args, **kwargs):
        """Answers to everybody."""
        return HttpResponse("extra")


class AuthorAdmin(ModelWebixAdmin):
    """Admin closed to the users that are not superusers, with an extra URL."""

    list_display = ["name"]
    only_superuser_views = True
    actions = [multiple_delete_action]

    def get_urls(self):
        """Adds a URL outside the generated views."""
        return [path("extra/", ExtraView.as_view(), name="app_name.author.extra")] + super().get_urls()


class BookAdmin(ModelWebixAdmin):
    """Admin closed to the users that are not superusers, with a custom create view."""

    list_display = ["title"]
    only_superuser_views = True
    create_view = ExtraView


class GenreAdmin(ModelWebixAdmin):
    """Admin that hides only the menu entry."""

    list_display = ["name"]
    only_superuser = True
    actions = [multiple_delete_action]


site.register(Author, AuthorAdmin)
site.register(Book, BookAdmin)
site.register(Genre, GenreAdmin)
site.register(ModelField, ModelFieldAdmin)

urlpatterns = [path("", include("tests.urls")), path("dwsuper/", site.urls)]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]

AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


@pytest.fixture(autouse=True)
def _user_agent_middleware(settings):
    """The admin views read request.user_agent."""
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")


@pytest.fixture
def staff_client(client):
    """Staff user, not superuser, with every Django permission on the models of this module."""
    user = get_user_model().objects.create_user(username="staff", password="x", is_staff=True)
    user.user_permissions.set(
        Permission.objects.filter(
            content_type__model__in=["author", "book", "genre", "modelfield", "logentry"],
        )
    )
    client.force_login(user)
    return client


@pytest.fixture
def su_client(client):
    """Superuser."""
    client.force_login(get_user_model().objects.create_superuser(username="su", password="x", email="su@x.it"))
    return client


@pytest.fixture
def author():
    """Author reached through the closed admin."""
    return Author.objects.create(name="Primo Levi")


@pytest.fixture
def genre():
    """Genre reached through the admin with `only_superuser` only."""
    return Genre.objects.create(name="Romanzo")


def url(model, name, app_label="app_name", **kwargs):
    """URL of a view of this module site."""
    return reverse("dwsuper:{}.{}.{}".format(app_label, model, name), kwargs=kwargs or None)


class TestOnlySuperuserViewsDeniesTheOtherUsers:
    """The staff user with every permission of the model is denied as a user without permission."""

    def test_list(self, staff_client):
        """The list page is denied."""
        assert staff_client.get(url("author", "list")).status_code == 403

    def test_list_json(self, staff_client, author):
        """The json loading of the list is denied."""
        assert staff_client.get(url("author", "list"), {"json": "1"}, **AJAX).status_code == 403

    def test_list_action(self, staff_client, author):
        """An action of the list is denied and does not run."""
        response = staff_client.post(url("author", "list"), {"action": "delete"}, **AJAX)
        assert response.status_code == 403
        assert Author.objects.filter(pk=author.pk).exists()

    def test_list_row_update(self, staff_client, author):
        """The row update from the list is denied and does not save."""
        response = staff_client.post(url("author", "list") + "?update", {"pk": author.pk, "name": "Calvino"}, **AJAX)
        assert response.status_code == 403
        author.refresh_from_db()
        assert author.name == "Primo Levi"

    def test_create(self, staff_client):
        """The create form is denied, in GET and in POST."""
        assert staff_client.get(url("author", "create")).status_code == 403
        assert staff_client.post(url("author", "create"), {"name": "Calvino", "bio": ""}).status_code == 403
        assert not Author.objects.filter(name="Calvino").exists()

    def test_update(self, staff_client, author):
        """The update form is denied, in GET and in POST."""
        assert staff_client.get(url("author", "update", pk=author.pk)).status_code == 403
        response = staff_client.post(url("author", "update", pk=author.pk), {"name": "Calvino", "bio": ""})
        assert response.status_code == 403
        author.refresh_from_db()
        assert author.name == "Primo Levi"

    def test_delete(self, staff_client, author):
        """The delete view is denied, in GET, in POST and in its json."""
        assert staff_client.get(url("author", "delete", pk=author.pk)).status_code == 403
        assert staff_client.get(url("author", "delete", pk=author.pk), {"json": "1"}, **AJAX).status_code == 403
        assert staff_client.post(url("author", "delete", pk=author.pk)).status_code == 403
        assert Author.objects.filter(pk=author.pk).exists()

    def test_extra_url(self, staff_client):
        """A URL added in get_urls is denied."""
        assert staff_client.get(url("author", "extra")).status_code == 403

    def test_custom_view(self, staff_client):
        """A custom view of the admin is denied."""
        assert staff_client.get(url("book", "create")).status_code == 403

    def test_generated_view_used_outside_the_urls(self, staff_client, rf):
        """A generated view used directly by other code still denies the permissions."""
        request = rf.get("/")
        request.user = get_user_model().objects.get(username="staff")
        view = site._registry[(Author, None)].get_list_view()()
        assert view.has_view_permission(request) is False
        assert view.has_add_permission(request) is False
        assert view.has_change_permission(request) is False
        assert view.has_delete_permission(request) is False

    def test_model_field_admin_of_the_package(self, staff_client):
        """The extra fields admin of the package is closed."""
        assert ModelFieldAdmin.only_superuser_views is True
        assert staff_client.get(url("modelfield", "list", app_label="dwextra_fields")).status_code == 403

    def test_log_entry_admin_of_the_package(self, staff_client):
        """The log entry admin of the package is closed."""
        assert webix_site._registry[(LogEntry, None)].only_superuser_views is True
        assert staff_client.get(reverse("dwadmin:admin.logentry.list")).status_code == 403

    def test_user_and_group_admins_of_the_package_stay_open(self):
        """The user and group admins hide only the menu entry."""
        assert webix_site._registry[(get_user_model(), None)].only_superuser_views is False
        assert webix_site._registry[(Group, None)].only_superuser_views is False


class TestOnlySuperuserViewsRefusesTheIncludes:
    """An include() in get_urls cannot be closed one view at a time: the admin refuses it."""

    def test_include_in_get_urls(self):
        """The URLs of the admin are not built."""

        class IncludeAdmin(ModelWebixAdmin):
            """Admin closed to the users that are not superusers, with an include in get_urls."""

            only_superuser_views = True

            def get_urls(self):
                """Adds an include outside the generated views."""
                return [path("nested/", include([path("extra/", ExtraView.as_view())]))] + super().get_urls()

        with pytest.raises(ImproperlyConfigured):
            IncludeAdmin(Author, AdminWebixSite(name="dwinclude")).urls


class TestOnlySuperuserViewsLetsTheSuperuserIn:
    """The superuser keeps reaching every view."""

    @pytest.mark.parametrize("name", ["list", "create", "update", "delete"])
    def test_views(self, su_client, author, name):
        """Every generated view answers."""
        kwargs = {} if name in ("list", "create") else {"pk": author.pk}
        assert su_client.get(url("author", name, **kwargs)).status_code == 200

    def test_list_json(self, su_client, author):
        """The json loading returns the rows."""
        response = su_client.get(url("author", "list"), {"json": "1"}, **AJAX)
        assert [row["name"] for row in response.json()["data"]] == ["Primo Levi"]

    def test_extra_url_and_custom_view(self, su_client):
        """The extra URL and the custom view answer."""
        assert su_client.get(url("author", "extra")).content == b"extra"
        assert su_client.get(url("book", "create")).content == b"extra"


class TestOnlySuperuserViewsSendsTheAnonymousToTheLogin:
    """The anonymous user gets the login redirect of the generated views."""

    def test_extra_url(self, client):
        """Also a URL that does not require the login by itself."""
        response = client.get(url("author", "extra"))
        assert response.status_code == 200
        assert "django_webix/redirect_to_login.js" in [t.name for t in response.templates]


class TestOnlySuperuserLeavesTheViewsOpen:
    """With `only_superuser` only the Django permissions still decide on the views."""

    @pytest.mark.parametrize("name", ["list", "create", "update", "delete"])
    def test_views(self, staff_client, genre, name):
        """Every view answers."""
        kwargs = {} if name in ("list", "create") else {"pk": genre.pk}
        assert staff_client.get(url("genre", name, **kwargs)).status_code == 200

    def test_list_json(self, staff_client, genre):
        """The json loading returns the rows."""
        response = staff_client.get(url("genre", "list"), {"json": "1"}, **AJAX)
        assert [row["name"] for row in response.json()["data"]] == ["Romanzo"]

    def test_create(self, staff_client):
        """The create saves."""
        staff_client.post(url("genre", "create"), {"name": "Saggio"})
        assert Genre.objects.filter(name="Saggio").exists()
