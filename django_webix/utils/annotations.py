from django.apps import apps
from django.db.models import Case, CharField, Model, Value, When


def annotate_display(model: type[Model], field_name: str) -> Case:
    """
    map field choices with display name, usefull in queryset annotate
    NB: with lazy strings str(v) is required
    :param model: the model class which refer the field
    :param field_name: model field name
    :return: django case expressions
    """

    return Case(
        *[When(**{field_name: k}, then=Value(str(v))) for k, v in model._meta.get_field(field_name).flatchoices],
        default=Value(""),
        output_field=CharField(),
    )


def annotate_contenttype_verbose(model: type[Model], field_name: str) -> Case:
    """
    map content type model with verbose name, usefull in queryset annotate
    :param model: the model class which refer the field
    :param field_name: model field name
    :return: django case expressions
    """

    return Case(
        *[
            When(**{field_name: ct_id}, then=Value(str(apps.get_model(ct_app_label, ct_model)._meta.verbose_name)))
            for ct_id, ct_app_label, ct_model in model.objects.values_list(
                f"{field_name}_id", f"{field_name}__app_label", f"{field_name}__model"
            )
            .order_by()
            .distinct()
        ],
        default=Value(""),
        output_field=CharField(),
    )
