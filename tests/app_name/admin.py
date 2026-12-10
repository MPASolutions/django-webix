"""Django built-in admin registrations per Author/Book/Genre/Chapter/Review.

Needed by the tests that use /admin/ (django.contrib.admin) next to the Webix
admin /dwadmin/.
"""

from django.contrib import admin

from .models import Author, Book, Chapter, Genre, Review

admin.site.register(Author)
admin.site.register(Book)
admin.site.register(Genre)
admin.site.register(Chapter)
admin.site.register(Review)
