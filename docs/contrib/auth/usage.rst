Auth
====

The ``django_webix.contrib.auth`` module provides Webix-compatible password reset views that
integrate with Django's authentication system. These views render as Webix JavaScript components
instead of standard HTML pages.


Installation
------------

.. image:: /static/screens/contrib_auth.png
   :alt: The password reset page of the demo: the email field and the button that sends the link


.. code-block:: bash

    $ pip install django-webix


Configuration
-------------

Add to ``INSTALLED_APPS``:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_webix',
        'django_webix.contrib.auth',
        # ...
    ]

Add URLs to your project ``urls.py``:

.. code-block:: python

    from django.urls import path, include

    urlpatterns = [
        # ...
        path('auth/', include('django_webix.contrib.auth.urls')),
        # ...
    ]


URL Patterns
------------

The auth module registers the following URL patterns:

.. list-table::
   :header-rows: 1
   :widths: 35 35 30

   * - URL
     - Name
     - Description
   * - ``password_reset/``
     - ``dwauth.password_reset.base``
     - Container view for the password reset flow
   * - ``password_reset/form/``
     - ``dwauth.password_reset.form``
     - Password reset request form (enter email)
   * - ``password_reset/done/``
     - ``dwauth.password_reset.done``
     - Confirmation page after email is sent
   * - ``reset/<uidb64>/<token>/``
     - ``dwauth.password_reset.confirm``
     - New password form (from email link)
   * - ``reset/done/``
     - ``dwauth.password_reset.complete``
     - Confirmation page after password is changed


Views
-----

All views inherit from both Django's auth views and django-webix views:

``WebixPasswordResetContainerView``
    A ``WebixTemplateView`` that renders the container for the password reset flow.
    Uses template ``django_webix/auth/password_reset/base.js``.

``WebixPasswordResetView``
    Combines ``PasswordResetView`` and ``WebixFormView``. Renders the email input form
    and sends the password reset email.

``WebixPasswordResetDoneView``
    Combines ``PasswordResetDoneView`` and ``WebixTemplateView``. Shows a confirmation
    message after the email is sent.

``WebixPasswordResetConfirmView``
    Combines ``PasswordResetConfirmView`` and ``WebixFormView``. Renders the new password
    form using the token from the email link.

``WebixPasswordResetCompleteView``
    Combines ``PasswordResetCompleteView`` and ``WebixTemplateView``. Shows a success
    message after the password is changed.


Forms
-----

``WebixPasswordResetForm``
    Extends both ``PasswordResetForm`` and ``WebixForm``. Adds a hidden ``username`` field
    that becomes visible when multiple users share the same email address.

``WebixSetPasswordForm``
    Extends both ``SetPasswordForm`` and ``WebixForm``. Renders the new password fields
    as Webix form elements.


Usage with Admin
----------------

The admin site (``AdminWebixSite``) has built-in password change views. The auth module is
useful when you need standalone password reset functionality outside the admin, for example
on a public-facing login page:

.. code-block:: html+django

    {# In your login template, add a link to the password reset #}
    <a href="{% url 'dwauth.password_reset.base' %}">Forgot password?</a>


Customization
-------------

Override templates by placing files in your project's template directory:

.. code-block:: text

    templates/
        django_webix/
            auth/
                password_reset/
                    base.js
                    password_reset_form.js
                    password_reset_done.js
                    password_reset_confirm.js
                    password_reset_complete.js
                    password_reset_email.html
                    password_reset_subject.txt
