"""Django built-in admin registrations per Author/Book/Genre/Chapter/Review.

Mirror minimal di dj/testapp/admin.py. Necessario per test che esercitano
/admin/ (django.contrib.admin) accanto al Webix admin /dwadmin/.
"""
from django.contrib import admin

from .models import Author, Book, Chapter, Genre, Review

admin.site.register(Author)
admin.site.register(Book)
admin.site.register(Genre)
admin.site.register(Chapter)
admin.site.register(Review)
