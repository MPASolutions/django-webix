from collections.abc import Callable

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
    the same fields.
    """

    fields = []
    current_model = model
    for part in lookup.split(LOOKUP_SEP):
        if current_model is None:
            break
        try:
            field = current_model._meta.pk if part == "pk" else current_model._meta.get_field(part)
        except FieldDoesNotExist:
            break
        if len(fields) > 0 and fields[-1].is_relation and getattr(field, "primary_key", False):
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


def check_lookups(lookups: list[str], lookup_allowed: Callable[[str], bool]) -> None:
    """Refuses the request, with a 400, at the first lookup sent by the client that is not allowed"""

    for lookup in lookups:
        if not lookup_allowed(lookup):
            raise SuspiciousOperation(f"Lookup not allowed: {lookup}")
