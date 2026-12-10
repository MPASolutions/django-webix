from django import template
from django.apps import apps
from django.core.exceptions import FieldDoesNotExist
from django.utils.text import capfirst

register = template.Library()


@register.simple_tag(takes_context=True)
def get_verbose_field_name(context: dict, model: str, field_name: str) -> str | None:
    """Returns verbose_name for a field."""

    app_label, model = model.split(".")
    model_class = apps.get_model(app_label=app_label, model_name=model)
    field = None
    for name in field_name.split("__"):
        try:
            field = model_class._meta.get_field(name)
        except FieldDoesNotExist:
            # name is probably a lookup or transform such as __contains
            break
        if field.related_model is not None:
            # field is a relation
            model_class = field.related_model
        else:
            # field is not a relation, any name that follows is probably a lookup or transform
            break
    # Django keeps the verbose names lowercase: the header starts with a capital, as in the admin
    return capfirst(field.verbose_name) if field else None
