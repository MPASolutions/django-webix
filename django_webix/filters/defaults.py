from django.db import models
from django.db.models import QuerySet
from django_filtersmerger import RequestFilter
from django_webix.utils.filters import decode_text_filters, from_dict_to_qset
from django_webix.utils.lookups import check_lookups, get_filter_paths, is_protected_lookup


def check_filter_lookups(request_filter: RequestFilter, model: type[models.Model], data: dict) -> None:
    """
    Refuses the paths of the filter that reach a protected model or field. A Webix list has already
    allowed only the paths it declares and marks the request: there the check is not repeated.
    """

    request = getattr(request_filter.get_params(), "request", None)
    if getattr(request, "webix_lookups_checked", False):
        return
    check_lookups(get_filter_paths(data), lambda lookup: not is_protected_lookup(model, lookup))


class DjangoBaseLockedWebixFilter(RequestFilter):
    """
    Mainly used in webgis interaction, actions "go to webgis"/"go to data" and wms filter selected features
    """

    PARAM = "LOCKEDFILTER"  # wms params must be uppercase

    def filter_queryset(self, queryset, **kwargs) -> QuerySet:
        locked_filters = self.get_param(self.PARAM)
        if locked_filters not in [None, ""]:
            locked_filters_dict = decode_text_filters(locked_filters)
            check_filter_lookups(self, queryset.model, locked_filters_dict)
            locked_qset = from_dict_to_qset(locked_filters_dict, model=queryset.model)
            return queryset.filter(locked_qset)
        else:
            return queryset


class DjangoBaseWebixFilter(RequestFilter):
    PARAM = "filters"

    def filter_queryset(self, queryset, **kwargs) -> QuerySet:
        filters = self.get_param(self.PARAM)
        if filters not in [None, ""]:
            filters_dict = decode_text_filters(filters)
            check_filter_lookups(self, queryset.model, filters_dict)
            qset = from_dict_to_qset(filters_dict, model=queryset.model)
            return queryset.filter(qset)
        else:
            return queryset
