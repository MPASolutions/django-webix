"""The client filters and sorts a list only on the paths the list declares."""

import json
from urllib.parse import urlencode

import pytest
from django.contrib.auth.models import AnonymousUser, Group, User
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.db.models import F
from django_filtersmerger import FilterMerger
from django_webix.contrib.admin import ModelWebixAdmin, site as webix_site
from django_webix.contrib.filter.filters.defaults import DjangoAdvancedOTFWebixFilter, DjangoAdvancedWebixFilter
from django_webix.contrib.filter.models import WebixFilter
from django_webix.contrib.filter.utils.config import is_path_enabled
from django_webix.contrib.filter.views import FilterSuggestExact
from django_webix.filters.defaults import DjangoBaseWebixFilter
from django_webix.views import WebixListView
from model_bakery import baker
from tests.app_name.models import Book


class BookColumnsListView(WebixListView):
    """Books with columns on a field, a related field, a renamed column and an annotation"""

    model = Book
    check_permissions = False
    fields = [
        {"field_name": "title", "datalist_column": '{id: "title", serverFilterType: "icontains"}'},
        {"field_name": "author__name", "datalist_column": '{id: "author__name", serverFilterType: "icontains"}'},
        {"field_name": "published_year", "datalist_column": '{id: "anno", serverFilterType: "numbercompare"}'},
        {"field_name": "author_label", "datalist_column": '{id: "author_label"}'},
    ]

    def get_initial_queryset(self):
        """A column on an annotation, which the model cannot resolve"""
        return super().get_initial_queryset().annotate(author_label=F("author__name"))


class GroupListView(WebixListView):
    """Groups, whose users are reachable through user__"""

    model = Group
    check_permissions = False
    fields = [{"field_name": "name", "datalist_column": '{id: "name"}'}]


def get_view(rf, view_class, filters=None, locked=None, sort=None, **attrs):
    """A list view instance on a POST like the one of the webix datatable"""
    data = {}
    if filters is not None:
        data["filters"] = json.dumps({"operator": "AND", "qsets": [{"path": p, "val": v} for p, v in filters]})
    if locked is not None:
        data["LOCKEDFILTER"] = json.dumps({"operator": "AND", "qsets": [{"path": p, "val": v} for p, v in locked]})
    if sort is not None:
        data["sort[]"] = sort
    request = rf.post("/", data)
    request.user = User.objects.get_or_create(username="lookup-user")[0]
    view = type("TestListView", (view_class,), attrs)()
    view.request = request
    view.kwargs = {}
    return view


@pytest.fixture
def books(db):
    """Two books of two authors, whose bio no column shows"""
    calvino = baker.make("app_name.Author", name="Calvino", bio="secret-a")
    eco = baker.make("app_name.Author", name="Eco", bio="secret-b")
    baker.make("app_name.Book", title="Il barone", author=calvino, isbn="b1", published_year=1957)
    baker.make("app_name.Book", title="Il nome della rosa", author=eco, isbn="b2", published_year=1980)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "path, val, count",
    [
        ("title__icontains", "barone", 1),
        ("author__name__icontains", "eco", 1),
        ("published_year__gte", "1960", 1),
        ("author_label__icontains", "calv", 1),
        ("id__in", [], 0),
        ("pk__isnull", False, 2),
    ],
)
def test_declared_paths_filter(rf, books, path, val, count):
    """Columns, annotated columns and the primary key filter as before"""
    view = get_view(rf, BookColumnsListView, filters=[(path, val)])
    assert view.get_queryset().count() == count


@pytest.mark.django_db
def test_column_id_is_a_declared_path(rf, books):
    """The client filters by column id, which can differ from the field name"""
    view = get_view(rf, BookColumnsListView)
    assert "anno" in view.get_lookup_paths()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "path",
    [
        "isbn__startswith",  # a field of the model that is not a column
        "author__bio__startswith",  # a field of a related model that is not a column
        "author__books__isbn__startswith",  # back and forth through the relations
        "author__pk__isnull",  # the column is author__name, not author
        "author_id__in",
    ],
)
def test_undeclared_paths_are_refused(rf, books, path, django_assert_num_queries):
    """A path that is not a column is refused before any query"""
    view = get_view(rf, BookColumnsListView, filters=[(path, "x")])
    with django_assert_num_queries(0), pytest.raises(SuspiciousOperation):
        view.get_queryset()


@pytest.mark.django_db
def test_undeclared_path_in_a_nested_group_is_refused(rf, books):
    """The paths of nested groups are checked too"""
    view = get_view(rf, BookColumnsListView)
    view.request = rf.post(
        "/",
        {
            "filters": json.dumps(
                {
                    "operator": "AND",
                    "qsets": [
                        {"path": "title__icontains", "val": "il"},
                        {"operator": "OR", "qsets": [{"path": "author__bio__startswith", "val": "s"}]},
                    ],
                }
            )
        },
    )
    with pytest.raises(SuspiciousOperation):
        view.get_queryset()


@pytest.mark.django_db
def test_locked_filter_on_primary_key_is_allowed(rf, books):
    """The selection sent by the map filters on the primary key"""
    pks = list(Book.objects.filter(title="Il barone").values_list("pk", flat=True))
    view = get_view(rf, BookColumnsListView, locked=[("id__in", pks)])
    assert view.get_queryset().count() == 1


@pytest.mark.django_db
def test_undeclared_locked_filter_is_refused(rf, books):
    """The locked filter comes from the client as well"""
    view = get_view(rf, BookColumnsListView, locked=[("author__bio__startswith", "s")])
    with pytest.raises(SuspiciousOperation):
        view.get_queryset()


@pytest.mark.django_db
def test_foreign_key_column_allows_the_key_only(rf, books):
    """A foreign key column filters on the key, never on the fields of the related model"""
    author_pk = Book.objects.get(title="Il barone").author_id
    for path in ["author", "author__in", "author_id", "author__id__in", "author__pk"]:
        view = get_view(rf, BookColumnsListView, filters=[(path, [author_pk] if "in" in path else author_pk)])
        view.fields = [{"field_name": "author", "datalist_column": '{id: "author"}'}]
        assert view.get_queryset().count() == 1, path
    view = get_view(rf, BookColumnsListView, filters=[("author__name__startswith", "C")])
    view.fields = [{"field_name": "author", "datalist_column": '{id: "author"}'}]
    with pytest.raises(SuspiciousOperation):
        view.get_queryset()


@pytest.mark.django_db
def test_password_is_never_allowed(rf, db):
    """The password stays out even when a list declares it, and the other fields of the user too"""
    user = User.objects.create_user("victim", password="x")
    group = Group.objects.create(name="g")
    user.groups.add(group)
    for lookup_paths in [[], ["user__password"]]:
        view = get_view(
            rf, GroupListView, filters=[("user__password__startswith", "pbkdf2")], lookup_paths=lookup_paths
        )
        with pytest.raises(SuspiciousOperation):
            view.get_queryset()
    view = get_view(rf, GroupListView, filters=[("user__username__startswith", "vic")])
    with pytest.raises(SuspiciousOperation):
        view.get_queryset()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "sort, allowed", [(["-title"], True), (["author__name", "-published_year"], True), (["isbn"], False)]
)
def test_sort_on_declared_paths_only(rf, books, sort, allowed):
    """The sort sent by the datatable follows the same rule of the filters"""
    view = get_view(rf, BookColumnsListView, sort=sort)
    if allowed:
        assert view.get_queryset().count() == 2
        return
    with pytest.raises(SuspiciousOperation):
        view.get_queryset()


@pytest.mark.django_db
@pytest.mark.parametrize("sort", [["-author__bio"], ["author__user__password"]])
def test_sort_on_undeclared_or_deep_paths_is_refused(rf, books, sort):
    """The order of the rows would reveal the value of an undeclared field"""
    view = get_view(rf, BookColumnsListView, sort=sort)
    with pytest.raises(SuspiciousOperation):
        view.get_queryset()


@pytest.mark.django_db
def test_lookup_paths_extend_the_list(rf, books):
    """`lookup_paths` declares paths that are not columns"""
    view = get_view(rf, BookColumnsListView, filters=[("isbn__startswith", "b1")], lookup_paths=["isbn"])
    assert view.get_queryset().count() == 1
    view = get_view(rf, BookColumnsListView, sort=["-author__bio"], lookup_paths=["author__bio"])
    assert view.get_queryset().count() == 2


@pytest.mark.django_db
def test_lookup_allowed_can_be_overridden(rf, books):
    """A list can widen the rule overriding `lookup_allowed`"""

    def lookup_allowed(self, lookup, lookup_paths):
        """Also the isbn, which is not a column"""
        return lookup.startswith("isbn") or super(type(self), self).lookup_allowed(lookup, lookup_paths)

    view = get_view(rf, BookColumnsListView, filters=[("isbn__startswith", "b")], lookup_allowed=lookup_allowed)
    assert view.get_queryset().count() == 2


@pytest.mark.django_db
def test_list_answers_400(client, books):
    """The list answers 400 to an undeclared filter or sort"""
    user = User.objects.create_user("lookup-client", password="x")
    client.force_login(user)
    filters = json.dumps({"operator": "AND", "qsets": [{"path": "author__bio__startswith", "val": "s"}]})
    # urlencoded like the webix datatable: multipart would lose the body filtersmerger reads
    for data in [{"filters": filters}, {"sort[]": ["author__bio"]}]:
        response = client.post(
            "/books/?json", urlencode(data, doseq=True), content_type="application/x-www-form-urlencoded"
        )
        assert response.status_code == 400


def test_admin_list_lookup_paths_reach_the_view():
    """`list_lookup_paths` of the admin becomes `lookup_paths` of its list"""

    class BookAdmin(ModelWebixAdmin):
        """An admin that lets the client filter on the isbn"""

        list_lookup_paths = ["isbn"]

    assert BookAdmin(Book, webix_site).get_list_view().lookup_paths == ["isbn"]


@pytest.mark.django_db
def test_base_filter_refuses_the_password_on_any_endpoint(db):
    """The map and the exports apply the list filters without the list: the password stays out there too"""
    flt = DjangoBaseWebixFilter()
    filters = {"operator": "AND", "qsets": [{"path": "user__password__startswith", "val": "p"}]}
    flt.set_params(FilterMerger(params={"filters": json.dumps(filters)}).get_params_proxy())
    with pytest.raises(SuspiciousOperation):
        flt.filter_queryset(Group.objects.all())


@pytest.fixture
def filter_config(settings):
    """The filter builder offers book, author (name and books only) and group"""
    settings.DJANGO_WEBIX_FILTER = {
        "models": {"app_name.book": {}, "app_name.author": {"fields": ["name", "books"]}, "auth.group": {}},
    }
    return settings


@pytest.mark.parametrize(
    "path, enabled",
    [
        ("title__exact", True),
        ("author__name__icontains", True),
        ("author_id__exact", True),
        ("author__id__in", True),
        ("author__bio__icontains", False),  # author offers only name and books
        ("author__books__isbn__exact", True),
        ("genres__name__exact", False),  # genre is not enabled
        ("user__password__startswith", False),
    ],
)
def test_advanced_filter_paths_follow_the_builder_config(filter_config, path, enabled):
    """An advanced filter walks only the fields the builder offers"""
    model = Group if path.startswith("user__") else Book
    assert is_path_enabled(model, path) is enabled


@pytest.mark.django_db
def test_otf_and_saved_filters_refuse_paths_the_builder_does_not_offer(filter_config, books):
    """Both the filter on the fly and the saved one are written by a client"""
    otf = {"condition": "AND", "not": False, "rules": [{"id": "author__bio", "operator": "startswith", "value": "s"}]}
    flt = DjangoAdvancedOTFWebixFilter()
    flt.set_params(FilterMerger(params={"OTFFILTER": json.dumps(otf)}).get_params_proxy())
    with pytest.raises(SuspiciousOperation):
        flt.filter_queryset(Book.objects.all())
    saved = WebixFilter.objects.create(
        title="bio",
        model="app_name.book",
        shared_edit_group=False,
        filter={"operator": "AND", "negate": False, "qsets": [{"path": "author__bio__startswith", "val": "s"}]},
    )
    flt = DjangoAdvancedWebixFilter()
    flt.set_params(FilterMerger(params={"ADVANCEDFILTER": str(saved.pk)}).get_params_proxy())
    with pytest.raises(SuspiciousOperation):
        flt.filter_queryset(Book.objects.all())


@pytest.mark.django_db
def test_suggest_exact_refuses_anonymous(rf, filter_config, books):
    """An anonymous request would read the values without the filters of a user"""
    request = rf.get("/")
    request.user = AnonymousUser()
    view = FilterSuggestExact()
    view.request = request
    with pytest.raises(PermissionDenied):
        view.get(request, field="app_name.author.name")


@pytest.mark.django_db
@pytest.mark.parametrize(
    "field, display_field",
    [("auth.user.password", None), ("app_name.author.bio", None), ("app_name.author.name", "bio")],
)
def test_suggest_exact_answers_only_on_offered_fields(rf, filter_config, books, field, display_field):
    """The suggestions of the builder never list the values of a field it does not offer"""
    request = rf.get("/", {"display_field": display_field} if display_field else {})
    request.user = User.objects.create_user("suggest-user", password="x")
    view = FilterSuggestExact()
    view.request = request
    assert json.loads(view.get(request, field=field).content) == {}
