Tutorial
========

The ``django_webix.contrib.tutorial`` module keeps a list of manuals and videos and shows it as a
Webix list: a click opens the PDF or the video in a modal window, in the same window or in a new
tab.


Configuration
-------------

.. image:: /static/screens/contrib_tutorial.png
   :alt: The list of the manuals in the demo: three PDF manuals with their names and descriptions


Add the app and run its migrations (app label ``dwtutorial``):

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_webix',
        'django_webix.contrib.tutorial',
        # ...
    ]

.. code-block:: bash

    $ python manage.py migrate

The models import ``django.contrib.gis.db.models``: the GeoDjango libraries (GDAL, GEOS) must be
installed, even though no field is geographic.

Include its URLs without a namespace:

.. code-block:: python

    from django.urls import include, path

    urlpatterns = [
        # ...
        path('', include('django_webix.contrib.tutorial.urls')),
    ]

The list is at ``<prefix>django-webix-tutorial/list``, name ``dwtutorial.tutorialitem.list``. It is
a Webix list page, opened like the others with ``load_js()`` in the content area.


Contents
--------

A ``TutorialItem`` is one manual or video:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Field
     - Description
   * - ``name``, ``description``
     - The two columns of the list.
   * - ``url``
     - Address of the file or of the video.
   * - ``tutorial_type``
     - ``pdf`` or ``video``: the icon of the row and the window that opens it.
   * - ``target``
     - ``iframe`` (modal window), ``_self`` (same window, the default) or ``_blank`` (new tab).
   * - ``area``
     - Optional ``TutorialArea``, a group with a unique ``name``.
   * - ``visible_from``, ``visible_to``
     - Days, both included, in which the item is listed. An empty bound leaves that side open.

Both models are registered on the Django admin (``django.contrib.admin``). They are not
registered on the Webix admin: register them there to manage them from it.


The list
--------

``TutorialListView`` shows the items visible today, ordered by name, with the type icon, the name
and the description. The list is read only: no add, change or delete, no actions, no toolbar, no
checkbox column. It needs the Django permission ``dwtutorial.view_tutorialitem``, as every
django-webix list.

``?area=<name>`` keeps only the items of the area with that name, so each part of an application
can link its own manuals:

.. code-block:: javascript

    load_js("{% url 'dwtutorial.tutorialitem.list' %}?area=Orders");

A click on a row opens the item by its ``target``:

* ``_self`` and ``_blank`` call ``window.open(url, target)``;
* ``iframe`` opens a modal window at 80% of the page (at least 800 x 600). A PDF goes in the Webix
  ``pdfviewer`` with its toolbar: the browser downloads the file with an AJAX request, so a URL on
  another domain must allow it (CORS). A video goes in an ``iframe`` whose address is ``url`` with
  ``?autoplay=1&modestbranding=1&rel=0&showinfo`` appended: use an embed URL without a query string,
  such as ``https://www.youtube.com/embed/<id>``.

The template is ``django_webix/tutorial/list.js``; it extends ``django_webix/generic/list.js``.


PDF viewer and pdf.js
---------------------

The ``pdfviewer`` needs pdf.js. The package ships pdf.js 4.7.76, the version Webix 11.4.1 asks for, in
``django_webix/pdfjs-4.7.76/`` of its static files (``pdf.min.mjs``, ``pdf.worker.min.mjs``, the Apache 2.0
``LICENSE`` of Mozilla), so the viewer works without reaching the internet and without settings.
``django_webix/static_meta.html`` defines ``load_pdfjs(callback)``: it loads that copy in ``window.pdfjsLib``,
points its worker to the copy, then calls ``callback``. Webix finds ``pdfjsLib`` already there and downloads
nothing; the tutorial list loads its PDF from the callback. A project that shows a ``pdfviewer`` of its own does
the same:

.. code-block:: javascript

    load_pdfjs(function () {
      if ($$("my_pdf") != undefined) {
        $$("my_pdf").load("binary->" + url);
      }
    });

A viewer created with ``url`` in its configuration, without ``load_pdfjs``, still takes pdf.js from
``webix.env.cdn``. ``webix.env.cdn`` stays ``cdn.webix.com`` for the other Webix extras (the libraries and fonts
of the exports). A project that overrides ``django_webix/static_meta.html`` keeps the ``load_pdfjs`` script, or
the tutorial PDFs stop opening.

``WEBIX_CDN`` chooses another place for every extra, pdf.js included: ``static_meta.html`` writes it in
``webix.env.cdn`` and ``load_pdfjs`` then leaves pdf.js to Webix, which takes it from
``<WEBIX_CDN>/extras/pdfjs/4.7.76/``. Set it to the URL of the folder that contains a copy of the Webix
``extras``:

.. code-block:: python

    WEBIX_CDN = "/static/webix-cdn"  # serves /static/webix-cdn/extras/pdfjs/4.7.76/pdf.min.mjs

The browser runs ``.mjs`` files as JavaScript modules and refuses them with a content type other than
JavaScript. Python maps ``.mjs`` to ``text/javascript``, so the ``runserver`` of ``django.contrib.staticfiles``
and storages that set the content type from the file name at ``collectstatic`` send the right one. A web server
that serves ``STATIC_ROOT`` itself needs ``mjs`` in its types: on nginx, check that ``mime.types`` maps ``mjs`` to
``text/javascript`` (or ``application/javascript``) and add it to the ``js`` line if it is missing.
