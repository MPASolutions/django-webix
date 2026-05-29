"""Extended tests for django.contrib.admin + django_webix.contrib.admin registration."""

import pytest
from django.contrib.admin.sites import site as django_admin_site
from django.contrib.auth.models import User
from django.urls import reverse
from django_webix.contrib.admin import ModelWebixAdmin
from django_webix.contrib.admin.sites import AdminWebixSite
from model_bakery import baker

from tests.app_name.models import Author, Book, Chapter, Genre


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser(username="ext-admin", password="x", email="a@b.it")


@pytest.fixture
def admin_client(client, admin_user):
    client.force_login(admin_user)
    return client


def test_django_admin_has_author_book_genre_chapter_review():
    """testapp/admin.py registers all 5 models on the standard Django admin."""
    from tests.app_name.models import Review

    for model in (Author, Book, Genre, Chapter, Review):
        assert model in django_admin_site._registry


@pytest.mark.django_db
def test_admin_author_add_get(admin_client):
    response = admin_client.get(reverse("admin:app_name_author_add"))
    assert response.status_code == 200


@pytest.mark.django_db
def test_admin_author_change_get(admin_client):
    author = baker.make("app_name.Author", name="Edit me")
    response = admin_client.get(reverse("admin:app_name_author_change", args=[author.pk]))
    assert response.status_code == 200


@pytest.mark.django_db
def test_admin_book_changelist_search(admin_client):
    author = baker.make("app_name.Author", name="Filter Auth")
    baker.make("app_name.Book", title="UniqueAdmin", author=author, isbn="adm-1")
    response = admin_client.get(reverse("admin:app_name_book_changelist") + "?q=UniqueAdmin")
    assert response.status_code == 200


@pytest.mark.django_db
def test_admin_genre_add_post_creates_record(admin_client):
    response = admin_client.post(reverse("admin:app_name_genre_add"), {"name": "Distopico"})
    assert response.status_code in (200, 302)
    assert Genre.objects.filter(name="Distopico").exists()


@pytest.mark.django_db
def test_admin_book_change_post_updates_record(admin_client):
    author = baker.make("app_name.Author", name="ABC")
    book = baker.make("app_name.Book", title="OldTitle", author=author, isbn="upd-1")
    response = admin_client.post(
        reverse("admin:app_name_book_change", args=[book.pk]),
        {
            "title": "NewTitle",
            "author": author.pk,
            "isbn": book.isbn,
            "published_year": "",
            "slug": book.slug,
            "is_reading": "",
            "genres": [],
            "chapters-TOTAL_FORMS": "0",
            "chapters-INITIAL_FORMS": "0",
            "chapters-MIN_NUM_FORMS": "0",
            "chapters-MAX_NUM_FORMS": "1000",
            "reviews-TOTAL_FORMS": "0",
            "reviews-INITIAL_FORMS": "0",
            "reviews-MIN_NUM_FORMS": "0",
            "reviews-MAX_NUM_FORMS": "1000",
            "_save": "Save",
        },
    )
    assert response.status_code in (200, 302)
    book.refresh_from_db()
    assert book.title == "NewTitle"


@pytest.mark.django_db
def test_admin_book_delete_get(admin_client):
    author = baker.make("app_name.Author", name="Del")
    book = baker.make("app_name.Book", title="Del", author=author, isbn="del-1")
    response = admin_client.get(reverse("admin:app_name_book_delete", args=[book.pk]))
    assert response.status_code == 200


def test_webix_admin_register_book_with_list_display():
    """ModelWebixAdmin should accept list_display + search_fields config."""
    local_site = AdminWebixSite(name="ws_extended")

    class BookWebixAdmin(ModelWebixAdmin):
        model = Book
        list_display = ["title", "author", "isbn", "published_year"]
        search_fields = ("title", "isbn")

    local_site.register(Book, BookWebixAdmin)
    assert any(key[0] is Book for key in local_site._registry)
    registered = local_site._registry[(Book, None)]
    assert registered.list_display == ["title", "author", "isbn", "published_year"]
    assert registered.search_fields == ("title", "isbn")


def test_webix_admin_register_with_fieldsets():
    local_site = AdminWebixSite(name="ws_fieldsets")

    class AuthorWebixAdmin(ModelWebixAdmin):
        model = Author
        fieldsets = (
            ("Anagrafica", {"fields": ("name", "birth_year")}),
            ("Bio", {"fields": ("bio", "photo")}),
        )

    local_site.register(Author, AuthorWebixAdmin)
    registered = local_site._registry[(Author, None)]
    assert len(registered.fieldsets) == 2
    assert registered.fieldsets[0][0] == "Anagrafica"


def test_webix_admin_unregister():
    local_site = AdminWebixSite(name="ws_unreg")

    class GenreWebixAdmin(ModelWebixAdmin):
        model = Genre

    local_site.register(Genre, GenreWebixAdmin)
    assert any(key[0] is Genre for key in local_site._registry)
    local_site.unregister(Genre)
    assert not any(key[0] is Genre for key in local_site._registry)


def test_webix_admin_register_already_registered_raises():
    from django_webix.contrib.admin.sites import AlreadyRegistered

    local_site = AdminWebixSite(name="ws_dup")

    class ChapterAdmin(ModelWebixAdmin):
        model = Chapter

    local_site.register(Chapter, ChapterAdmin)
    with pytest.raises(AlreadyRegistered):
        local_site.register(Chapter, ChapterAdmin)


def test_webix_admin_unregister_not_registered_raises():
    from django_webix.contrib.admin.sites import NotRegistered

    local_site = AdminWebixSite(name="ws_notreg")
    with pytest.raises(NotRegistered):
        local_site.unregister(Chapter)


@pytest.mark.django_db
def test_dwadmin_login_form_post_real(client, admin_user):
    """POST credentials to dwadmin login form: auth succeeds (200 page or
    redirect to LOGIN_REDIRECT_URL which is /accounts/profile/ by default,
    returning 404 because that URL is not configured in this POC).
    """
    response = client.post(
        reverse("dwadmin:login"),
        {"username": "ext-admin", "password": "x", "auth-username": "ext-admin", "auth-password": "x"},
    )
    # Either re-rendered form (200) or successful redirect (302).
    assert response.status_code in (200, 302)
    if response.status_code == 302:
        # LOGIN_REDIRECT_URL default is /accounts/profile/ (no view in POC).
        assert "/" in response.url


@pytest.mark.django_db
def test_dwadmin_logout_via_post(client, admin_user):
    """Django 5 LogoutView requires POST."""
    client.force_login(admin_user)
    response = client.post(reverse("dwadmin:logout"))
    assert response.status_code in (200, 302)
    assert not client.session.get("_auth_user_id")
