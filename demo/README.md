# django-webix demo

A small Django project that uses django-webix the way an application would: a library with authors, books,
chapters and reviews. Every page is a working example of the package, and the **Code** button over the page shows
the source files behind it. The same files are included by the documentation, and the screenshots of the
documentation are taken from these pages.

## Setup, run and test

From the root of the repository:

```bash
make demo-setup                                     # once: demo/.venv, Font Awesome Free, the sample data
export DJANGO_WEBIX_DEMO_WEBIX=/path/to/webix/codebase
make demo                                           # http://127.0.0.1:8000, user demo, password demo
make demo-test                                      # the tests of the demo
make screenshots                                    # the screenshots of the documentation
```

The demo needs Webix PRO. Requirements, what every command does and the usual problems are in the page
"Demo and tests" of the documentation, `docs/demo_and_tests.rst`.

## Layout

```
demo/
  setup.sh               run by make demo-setup
  screenshots.py         run by make screenshots: the images of docs/static/screens
  demo_project/          settings, urls, the shell of the demo
    menu.py              the examples: side menu, home page and Code window come from here
    sites.py             the admin site of the package used as shell (login, menu, home page)
    views.py             the Code window
    templates/demo/      index (menu and bar of the example), home page, Code window
  library/               the application of the examples
    models.py            Author, Genre, Book, Chapter, Paragraph, Review
    examples/            one small file per example, included by the documentation
    templates/library/   templates of the examples
    management/commands/demo_data.py
  tests/                 every entry of the menu answers, with its Code window; the contrib pages
  .venv/, .vendor/       made by setup.sh, ignored by git
```

## Add an example

1. Write the example in a file of its own under `library/examples/` (or in a new app of the demo), with its url in
   `library/urls.py`.
2. Append an entry to `ENTRIES` in `demo_project/menu.py`, in the position it takes inside its section:

```python
MenuEntry("wizard", _("Book wizard"), "library.book.wizard_create",
          _("A book filled in three steps."), _("Fill the title, then press Next."),
          ["library/examples/wizard_book.py"]),
```

The arguments are the section (`generic`, `inline`, `nested`, `admin`, `wizard`, `contrib`), the title, the url
name, one line on what the page shows, one line on what to try, and the files the Code window shows (paths inside
`demo/`, the only files it reads). A url that needs a primary key takes `sample=Book`: the entry opens the first
book. A section appears in the menu and on the home page as soon as it has an entry; no template changes.

3. When the documentation shows the page, add a method `shot_<section>_<page>` to `Shots` in `screenshots.py`: it
   opens the page with `self.open("<url name>")` and does what the image must show; `make screenshots` saves it as
   `docs/static/screens/<section>_<page>.png`.

## Markers for the documentation

The example files mark their parts with comments:

```python
# [start-list]
class BookListView(WebixListView):
    ...
# [end-list]
```

The documentation includes a whole file or one part of it:

```rst
.. literalinclude:: ../../demo/library/examples/list_books.py
   :start-after: # [start-list]
   :end-before: # [end-list]
```

The Code window hides the marker lines.
