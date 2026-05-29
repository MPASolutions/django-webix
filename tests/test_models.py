import pytest
from model_bakery import baker

from tests.app_name.models import Author


@pytest.mark.django_db
def test_author_str(author):
    assert str(author) == "Italo Calvino"


@pytest.mark.django_db
def test_book_str(book):
    assert str(book) == "Il barone rampante"


@pytest.mark.django_db
def test_book_author_relation(book, author):
    assert book.author == author
    assert author.books.count() == 1


@pytest.mark.django_db
def test_bakery_creates_multiple_books(author):
    baker.make("app_name.Book", author=author, _quantity=3, _fill_optional=True)
    assert Author.objects.get(pk=author.pk).books.count() == 3


@pytest.mark.django_db
def test_book_isbn_unique():
    author = baker.make("app_name.Author")
    baker.make("app_name.Book", author=author, isbn="1234567890123")
    with pytest.raises(Exception):
        baker.make("app_name.Book", author=author, isbn="1234567890123")
