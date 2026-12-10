Class Reference
===============

Models
------
.. autoclass:: django_webix.contrib.extra_fields.models.ModelField
    :members:
.. autoclass:: django_webix.contrib.extra_fields.models.ModelFieldChoice
    :members:
.. autoclass:: django_webix.contrib.extra_fields.models.ModelFieldValue
    :members:
.. autoclass:: django_webix.contrib.extra_fields.models_mixin.ExtraFieldsModel
    :members:

Fields
------
.. autoclass:: django_webix.contrib.extra_fields.fields.NotDbColumnField
    :members:

Managers
--------
.. autoclass:: django_webix.contrib.extra_fields.managers.ExtraFieldsManager
    :members:
.. autoclass:: django_webix.contrib.extra_fields.managers.ExtraFieldsQuerySet
    :members:
.. autofunction:: django_webix.contrib.extra_fields.managers.add_extra_fields_to_queryset

Forms
-----
.. autoclass:: django_webix.contrib.extra_fields.forms.ModelFieldCreateForm
    :members:
.. autoclass:: django_webix.contrib.extra_fields.forms.ModelFieldUpdateForm
    :members:
.. autoclass:: django_webix.contrib.extra_fields.forms.ModelFieldChoiceForm
    :members:
.. autoclass:: django_webix.contrib.extra_fields.forms.ModelFieldValueForm
    :members:

Admin
-----
.. autoclass:: django_webix.contrib.extra_fields.dwadmin.ModelFieldAdmin
    :members:
.. autoclass:: django_webix.contrib.extra_fields.dwadmin.ModelFieldChoiceInline
    :members:
.. autoclass:: django_webix.contrib.extra_fields.dwadmin_inline_utils.ModelFieldValueInline
    :members:
.. autoclass:: django_webix.contrib.extra_fields.dwadmin_inline_utils.ModelFieldValueFormSet
    :members:
.. autofunction:: django_webix.contrib.extra_fields.dwadmin_inline_utils.has_model_fields

Views
-----
.. autoclass:: django_webix.contrib.extra_fields.views.ModelFieldConfigView
    :members:

Utils
-----
.. autofunction:: django_webix.contrib.extra_fields.utils_cache.set_cache_extra_fields
