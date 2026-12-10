"""Fields added to the members from the admin, without a migration: django_webix.contrib.extra_fields

Member inherits ExtraFieldsModel (see models_contrib.py). Every ModelField of the model becomes a hidden column of
the list and a row of the "Extra fields" tab of the form; the values are rows of ModelFieldValue.
"""

from demo_project.sites import site
from django.utils.translation import gettext_lazy as _
from django_webix.contrib import admin
from django_webix.contrib.extra_fields.dwadmin import ModelFieldAdmin
from django_webix.contrib.extra_fields.models import ModelField
from django_webix.views.generic.actions import multiple_delete_action
from library.models import Member


# [start-member]
@admin.register(Member, site=site)
class MemberAdmin(admin.ModelWebixAdmin):
    """The members: the extra fields come after the columns and the fields written here"""

    title = _("Members")
    list_display = ["name", "email", "city", "joined"]
    # an action brings the column of the checkboxes, whose header menu shows the hidden extra fields
    actions = [multiple_delete_action]
    fields = ["name", "email", "phone", "city", "joined"]
    ordering = ["name"]


# [end-member]


# [start-fields]
# the definitions of the extra fields: the package gives the admin, the project chooses the site that shows it
site.register(ModelField, admin_class=ModelFieldAdmin)
# [end-fields]
