from collections.abc import Callable

from django.apps import apps
from django.conf import settings
from django.core.exceptions import FieldDoesNotExist, SuspiciousOperation
from django.db import models
from django.db.models.constants import LOOKUP_SEP


def get_filter_paths(data: dict | None) -> list[str]:
    """Paths of a qsets payload, nested groups included, walked like from_dict_to_qset does"""

    paths = []
    if not isinstance(data, dict):
        return paths
    if "qsets" in data and "operator" in data:
        for data_qset in data.get("qsets") or []:
            paths += get_filter_paths(data_qset)
    elif data.get("path") is not None:
        paths.append(str(data.get("path")))
    return paths


def is_password_lookup(lookup: str) -> bool:
    """The password hash must never be filtered or sorted on, on any model and through any relation"""

    return "password" in lookup.split(LOOKUP_SEP)


def get_lookup_fields(model: type[models.Model], lookup: str) -> list[models.Field]:
    """
    Model fields walked by a lookup, in order. The walk ends at the first part that is not a field
    (a lookup, a transform, a key of a JSONField or an annotation) and after a field that is not a
    relation. A foreign key reached by its attname is the key itself and the primary key reached
    through a relation is dropped, so that `conferente`, `conferente_id` and `conferente__id` walk
    the same fields. A primary key that is a relation in turn (OneToOneField primary key, parent link
    of multi-table inheritance) is walked when the lookup goes on into its model, as Django does.
    """

    fields = []
    current_model = model
    parts = lookup.split(LOOKUP_SEP)
    for index, part in enumerate(parts):
        if current_model is None:
            break
        try:
            field = current_model._meta.pk if part == "pk" else current_model._meta.get_field(part)
        except FieldDoesNotExist:
            break
        if len(fields) > 0 and fields[-1].is_relation and getattr(field, "primary_key", False):
            rest = LOOKUP_SEP.join(parts[index + 1 :])
            if not field.is_relation or len(get_lookup_fields(field.related_model, rest)) == 0:
                break
        fields.append(field)
        current_model = field.related_model if field.is_relation else None
    return fields


def is_lookup_allowed(model: type[models.Model], lookup: str, paths: list[str]) -> bool:
    """
    A lookup is allowed when it walks exactly the fields of one of the paths, whatever lookups and
    transforms follow, and never the password. Paths the model cannot resolve (annotations) are
    compared as text.
    """

    if is_password_lookup(lookup):
        return False
    lookup_fields = get_lookup_fields(model, lookup)
    for path in paths:
        path_fields = get_lookup_fields(model, path)
        if len(path_fields) > 0 and path_fields == lookup_fields:
            return True
        if len(path_fields) == 0 and (lookup == path or lookup.startswith(path + LOOKUP_SEP)):
            return True
    return False


def get_concrete_label(label: str) -> str:
    """Label of the concrete model of a proxy, that shares its table; other labels stay as they are"""

    try:
        return apps.get_model(label)._meta.concrete_model._meta.label_lower
    except (LookupError, ValueError):
        return label.lower()


def get_protected_lookups() -> dict:
    """
    Models and fields a lookup sent by the client never reaches, read from WEBIX_PROTECTED_LOOKUPS:
    `models` (labels), `fields` (label: field names), `allowed` (label of the model of the request:
    paths let through anyway). Each key of the setting replaces its default, the others keep it.
    A proxy in `models` and `fields` stands for its concrete model.
    """

    oauth_models = [
        getattr(settings, "OAUTH2_PROVIDER_{}_MODEL".format(name), "oauth2_provider.{}".format(model))
        for name, model in (
            ("APPLICATION", "Application"),
            ("ACCESS_TOKEN", "AccessToken"),
            ("REFRESH_TOKEN", "RefreshToken"),
            ("GRANT", "Grant"),
            ("ID_TOKEN", "IDToken"),
        )
    ]
    defaults = {
        "models": oauth_models + ["sessions.Session", "authtoken.Token"],
        "fields": {settings.AUTH_USER_MODEL: ["email", "last_login", "is_superuser", "is_staff"]},
        "allowed": {},
    }
    custom = getattr(settings, "WEBIX_PROTECTED_LOOKUPS", {})
    protected = {key: custom.get(key, value) for key, value in defaults.items()}
    fields = {}
    for label, names in protected["fields"].items():
        fields.setdefault(get_concrete_label(label), []).extend(names)
    return {
        "models": [get_concrete_label(label) for label in protected["models"]],
        "fields": fields,
        "allowed": {label.lower(): list(paths) for label, paths in protected["allowed"].items()},
    }


def is_protected_model(model: type[models.Model]) -> bool:
    """The model is one of the protected models: a client never reads it through a generic endpoint"""

    return model._meta.concrete_model._meta.label_lower in get_protected_lookups()["models"]


def is_protected_lookup(model: type[models.Model], lookup: str) -> bool:
    """
    A lookup sent by the client reaches the password, a protected model or a protected field.
    The paths allowed for the model of the request go through, the password never does.
    """

    if is_password_lookup(lookup):
        return True
    protected = get_protected_lookups()
    lookup_fields = get_lookup_fields(model, lookup)
    for path in protected["allowed"].get(model._meta.label_lower, []):
        if get_lookup_fields(model, path) == lookup_fields:
            return False
    for field in lookup_fields:
        # a generic foreign key has no model to check: refused
        if field.is_relation and field.related_model is None:
            return True
        if field.is_relation and field.related_model._meta.concrete_model._meta.label_lower in protected["models"]:
            return True
        if not field.is_relation and field.name in protected["fields"].get(field.model._meta.label_lower, []):
            return True
    return False


def check_lookups(lookups: list[str], lookup_allowed: Callable[[str], bool]) -> None:
    """Refuses the request, with a 400, at the first lookup sent by the client that is not allowed"""

    for lookup in lookups:
        if not lookup_allowed(lookup):
            raise SuspiciousOperation(f"Lookup not allowed: {lookup}")
