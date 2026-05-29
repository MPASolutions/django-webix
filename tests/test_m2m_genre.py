import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from model_bakery import baker

from tests.app_name.models import Book, Genre


@pytest.fixture
def auth_client(db, client):
    user = User.objects.create_superuser(username="admin", password="x", email="a@b.it")
    client.force_login(user)
    return client


@pytest.mark.django_db
def test_m2m_create_assigns_genres(auth_client, author):
    """WebixModelForm pre-processes M2M as comma-separated string in
    get_fields_data_with_prefix (forms.py:112). Test the actual contract."""
    fiction = baker.make("app_name.Genre", name="Fiction")
    drama = baker.make("app_name.Genre", name="Drama")

    response = auth_client.post(
        reverse("app_name:book.create"),
        {
            "title": "Il visconte dimezzato",
            "author": author.pk,
            "isbn": "9788804668305",
            "published_year": 1952,
            "genres": f"{fiction.pk},{drama.pk}",
        },
    )
    assert response.status_code in (200, 302)
    book = Book.objects.get(title="Il visconte dimezzato")
    assert set(book.genres.values_list("name", flat=True)) == {"Fiction", "Drama"}


@pytest.mark.django_db
def test_m2m_update_replaces_genres(auth_client, book):
    g1 = baker.make("app_name.Genre", name="Adventure")
    g2 = baker.make("app_name.Genre", name="Classic")
    book.genres.add(g1)

    response = auth_client.post(
        reverse("app_name:book.update", kwargs={"pk": book.pk}),
        {
            "title": book.title,
            "author": book.author.pk,
            "isbn": book.isbn,
            "published_year": book.published_year,
            "genres": str(g2.pk),
        },
    )
    assert response.status_code in (200, 302)
    book.refresh_from_db()
    assert set(book.genres.values_list("name", flat=True)) == {"Classic"}


@pytest.mark.django_db
def test_genre_reverse_relation(book, genre):
    book.genres.add(genre)
    assert genre.books.count() == 1
    assert genre.books.first() == book
