Demo and tests
==============

The repository has a test suite, browser tests, a demo project and this documentation. Every one of them starts
with one command run from the root of the repository: ``make help`` lists them.

.. code-block:: bash

    make setup          # once: .venv with the package, the test tools, sphinx and playwright
    make test           # the test suite, without browser
    make test-browser   # the browser tests (playwright, chromium and Webix PRO)
    make demo-setup     # once: demo/.venv and the sample data
    make demo           # the demo on http://127.0.0.1:8000, user demo, password demo
    make demo-test      # the tests of the demo
    make docs           # this documentation in docs/_build/html
    make screenshots    # the screenshots of this documentation, taken from the demo

When something is missing a command stops before doing anything and says what is missing and the command that
fixes it:

.. code-block:: text

      Missing: the virtualenv of the tests in .venv
      Fix:     make setup


Requirements
------------

- Linux or macOS with ``make``, ``git`` and ``curl``.
- `uv <https://docs.astral.sh/uv/>`_. It also downloads Python 3.12 when the system has none.
- Access to the repositories of ``django-dal`` and ``django-filtersmerger`` on the GitLab of MPA Solutions
  (``ssh://git@gitlab.mpasol.it:11222/devel/...``), or clones of them (see `Problems`_). The packages with the same
  names on PyPI are unrelated and do not work.
- Webix PRO 11.4.1 for the browser tests, the demo and the screenshots: the ``codebase`` folder of the Webix package,
  the one with ``webix.min.js``, ``webix.min.css``, ``skins/`` and ``fonts/``. It is a commercial library and is
  not part of the repository. Webix Standard (GPL) is not enough: see `Webix Standard is not enough`_.
- Optional: Font Awesome 6 Pro. Without it ``make demo-setup`` downloads Font Awesome Free.
- Optional: ``pngquant``, to compress the screenshots.

The test suite (``make test``) and the documentation (``make docs``) need neither Webix nor a browser.


Tests
-----

1. Create the virtualenv of the tests:

   .. code-block:: bash

       make setup

   ``uv sync`` creates ``.venv`` with django-webix from the checkout in editable mode, every extra (``dev``),
   sphinx (group ``docs``) and playwright (group ``browser``). django-dal and django-filtersmerger come from their
   git repositories (``[tool.uv.sources]`` of ``pyproject.toml``). The first run downloads everything and takes a
   few minutes; later runs only align ``.venv`` with ``uv.lock``.

2. Run the test suite:

   .. code-block:: bash

       make test

   It runs ``pytest tests/`` with the settings of ``tests/settings.py`` and an SQLite database: a few thousand tests
   in about three minutes. The browser tests are skipped (``s`` in the output, ``skipped`` in the summary);
   everything else must pass.

3. Run the browser tests. They drive the real pages of the package in Chromium, so they need Webix PRO and the
   browser of playwright, downloaded once:

   .. code-block:: bash

       .venv/bin/python -m playwright install --only-shell chromium
       export DJANGO_WEBIX_TEST_WEBIX=/path/to/webix/codebase
       make test-browser

   ``make test-browser`` runs ``tests/*_browser.py`` and ``tests/test_webix_template_injection.py``, a few hundred
   tests in about five minutes, none skipped. Here a missing Webix folder, playwright or Chromium is an error that
   names the fix, not a skipped test.

Other ways to run the suite:

- ``make coverage``: the suite with the coverage report (``htmlcov/index.html``).
- ``make lint``: black, isort and flake8 with the settings of ``pyproject.toml``.
- ``.venv/bin/python -m pytest tests/test_wizard.py -k summary``: a part of the suite.
- ``tox``: the suite on Python 3.12 with Django 6.0, in a virtualenv of its own. It installs django-dal and
  django-filtersmerger from clones next to the repository (``../django-dal`` and ``../django-filtersmerger``).
- Without uv: ``pip install "git+ssh://git@gitlab.mpasol.it:11222/devel/django-dal.git"
  "git+ssh://git@gitlab.mpasol.it:11222/devel/django-filtersmerger.git"``, then ``pip install -e ".[dev]"`` and
  ``pytest tests/``, as the CI does.


Demo
----

The demo is a small Django project in ``demo/``: a library with authors, books, chapters, paragraphs and reviews.
Every page of its side menu is an example of the package, and the **Code** button over the page shows the source
files behind it. The examples and the screenshots of this documentation come from it.

1. Create the virtualenv and the data of the demo:

   .. code-block:: bash

       make demo-setup

   ``demo/setup.sh`` creates ``demo/.venv``, installs django-webix from the checkout with the requirements of the
   demo (``demo/requirements.txt``), django-dal and django-filtersmerger, downloads Font Awesome Free into
   ``demo/.vendor/fontawesome`` when ``DJANGO_WEBIX_DEMO_FONTAWESOME`` is not set, creates ``demo/db.sqlite3`` and
   loads the sample data: 50 books of 16 invented authors with chapters, paragraphs, reviews and covers, the members
   and the manuals of the contrib pages, and the superuser ``demo`` with password ``demo``. Run it again at any time:
   the virtualenv is kept and the data is created again. ``demo/.venv/bin/python demo/manage.py demo_data`` resets
   the data alone.

2. Run the demo:

   .. code-block:: bash

       export DJANGO_WEBIX_DEMO_WEBIX=/path/to/webix/codebase
       make demo

   Open http://127.0.0.1:8000 and log in as ``demo`` / ``demo``. ``DEMO_PORT=8080 make demo`` uses another port.
   The side menu has the sections of the examples: generic views, inlines, nested inlines, admin, wizard and the
   contrib applications. The bar over every page says what the page shows and what to try.

3. Run the tests of the demo:

   .. code-block:: bash

       make demo-test

   They run with the settings of the demo, in ``demo/.venv``: the sample data loads twice with the same result,
   the page of every menu entry answers and so does its Code window. They need no Webix and take about half a
   minute.

To add an example, see ``demo/README.md``.


Documentation
-------------

.. code-block:: bash

    make docs

It builds the HTML pages in ``docs/_build/html`` (open ``docs/_build/html/index.html``) with the sphinx of
``.venv``. The code examples are included from the files of the demo with ``literalinclude``: a change to an
example changes the documentation too.

The screenshots of the documentation come from the demo:

.. code-block:: bash

    demo/.venv/bin/python -m playwright install --only-shell chromium   # once
    export DJANGO_WEBIX_DEMO_WEBIX=/path/to/webix/codebase
    make screenshots

``demo/screenshots.py`` starts the demo on a free port with a database of its own and the sample data, so the
images are the same at every run and the database of ``make demo`` is not touched. It logs in as ``demo``, opens
the pages the way a user does and saves each one at 1280x720 in ``docs/static/screens/<section>_<page>.png``,
compressed with ``pngquant`` when it is installed; it takes about a minute. The images of the documentation are
taken with Font Awesome Pro (``DJANGO_WEBIX_DEMO_FONTAWESOME``): with the Free edition a few icons are missing. The
two admin pages are also saved as ``docs/static/django_webix_admin_list.png`` and ``django_webix_admin_form.png``,
shown by the first page of the documentation. ``--only wizard_summary admin_form`` takes some of them,
``--out <folder>`` writes them elsewhere. A JavaScript error in a page is printed at the end and the command fails.


Environment variables
---------------------

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Variable
     - Meaning
   * - ``DJANGO_WEBIX_TEST_WEBIX``
     - Webix PRO ``codebase`` folder for the browser tests. Without it ``make test`` skips them and
       ``make test-browser`` stops.
   * - ``DJANGO_WEBIX_TEST_BROWSER_REQUIRED``
     - Set by ``make test-browser``: a missing prerequisite of the browser tests stops pytest instead of skipping
       them.
   * - ``DJANGO_WEBIX_DEMO_WEBIX``
     - Webix PRO ``codebase`` folder for the demo and the screenshots, served as the ``webix`` static folder.
   * - ``DJANGO_WEBIX_DEMO_FONTAWESOME``
     - Font Awesome folder (``css/all.min.css`` and ``webfonts/``) for the demo. Default: the Font Awesome Free that
       ``make demo-setup`` downloads in ``demo/.vendor/fontawesome``.
   * - ``DJANGO_DAL_PATH``, ``DJANGO_FILTERSMERGER_PATH``
     - Clones of django-dal and django-filtersmerger for ``make demo-setup``. Default: ``../django-dal`` and
       ``../django-filtersmerger``; without a clone the git repository is used.
   * - ``DEMO_PORT``
     - Port of ``make demo`` (default 8000).
   * - ``PYTHON_VERSION``
     - Python of ``make setup`` (default 3.12).


Webix Standard is not enough
----------------------------

Webix Standard 11.4.0, the GPL edition published on npm as ``webix``, was tried in place of Webix PRO with the demo,
and the package does not run on it. Webix Standard registers the PRO views only as placeholders that print "GPL
version doesn't support ... You need Webix PRO", and it lacks other PRO parts that the templates use:

- the login form draws and the login works, but the page after it stays blank. ``django_webix/include/utils.js``
  extends ``webix.ui.datafilter.dateRangeFilter`` as soon as it loads and ``django_webix/admin/base_site.html``
  starts ``webix.CustomScroll``: both are missing, so the scripts of every page stop with a ``TypeError``;
- with those two errors bypassed in the browser for the trial, the forms draw but the lists and the admin lists draw
  no rows: the column menu of the lists (``headerMenu``) and the PRO header filters (``richSelectFilter``,
  ``serverRichSelectFilter``, ``serverMultiSelectFilter``, ``serverDateRangeFilter``) are unknown to Webix Standard;
- ``multicombo``, ``checksuggest`` and ``daterangepicker`` in the forms and the PDF viewer (``pdfviewer``,
  ``pdfbar``) of the tutorial and sender apps are placeholders, and the select-all row that
  ``django_webix/include/utils/_fix_checksuggest_select_all.js`` adds to ``checksuggest`` raises a ``TypeError``.

So neither the demo, the browser tests nor the screenshots can run on Webix Standard.

Font Awesome Free works in place of the Pro edition: the pages are complete, a few icons of the Pro set
(``far fa-filter``, ``fal`` light icons, ``fa-inbox-in``, ``fa-arrow-to-bottom``, ``fa-globe-pointer``,
``fa-map-marker-alt-slash``) show as empty squares.


Problems
--------

**Webix is missing.** ``make demo``, ``make screenshots`` and ``make test-browser`` stop with
``Missing: Webix PRO``. Point the variable to the ``codebase`` folder of Webix PRO, the one that holds
``skins/compact.min.css``, not to the folder of the whole package:
``export DJANGO_WEBIX_DEMO_WEBIX=/path/to/webix/codebase`` (``DJANGO_WEBIX_TEST_WEBIX`` for the tests).

**The browser of playwright is missing.** ``playwright cannot start chromium`` or ``Missing: the browser of
playwright``: run ``.venv/bin/python -m playwright install --only-shell chromium`` for the tests,
``demo/.venv/bin/python -m playwright install --only-shell chromium`` for the screenshots. On a Linux without the
libraries of Chromium, ``sudo .venv/bin/python -m playwright install-deps chromium`` installs them.

**uv is missing.** ``Missing: uv``: install it with ``curl -LsSf https://astral.sh/uv/install.sh | sh`` (or see
https://docs.astral.sh/uv/getting-started/installation/), open a new shell and run the command again.

**django-dal or django-filtersmerger cannot be installed.** ``make setup`` and ``make demo-setup`` clone them over
ssh from the GitLab of MPA Solutions: the ssh key of the user must be accepted there
(``ssh -T -p 11222 git@gitlab.mpasol.it``). Without access, clone them from a machine that has it and put the clones
next to this repository (``../django-dal`` and ``../django-filtersmerger``): ``make demo-setup`` and ``tox`` use
them, or set ``DJANGO_DAL_PATH`` and ``DJANGO_FILTERSMERGER_PATH``. For ``make setup``, install the clones on top:
``uv pip install --python .venv/bin/python -e ../django-dal -e ../django-filtersmerger``. Do not install them from
PyPI: the packages with the same names there stop at 1.0.0 and break on current Django.

**ModuleNotFoundError: No module named 'django_user_agents.parsers'.** django-webix ships a ``django_user_agents``
module that replaces the old ``django-user-agents`` package. A virtualenv made before that change still has the old
package, which hides the module. ``make test`` stops with ``Missing: the django_user_agents module of this
repository`` and the fix:

.. code-block:: bash

    uv sync --extra dev --group docs --group browser --reinstall-package django-webix

``make demo-setup`` always reinstalls django-webix in ``demo/.venv``, and when it finds the old package there it
removes it and installs django-webix again: run it again when the demo or ``make demo-test`` fails with this error.

**Port 8000 is in use.** ``make demo`` says ``Error: That port is already in use``: ``DEMO_PORT=8080 make demo``.

**The browser tests are skipped.** ``make test`` skips them on purpose; ``make test-browser`` runs them. With plain
pytest they run when ``DJANGO_WEBIX_TEST_WEBIX`` points to Webix and playwright with its Chromium is installed.
