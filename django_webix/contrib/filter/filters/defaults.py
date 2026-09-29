import json

from django.db.models import Q, QuerySet
from django_filtersmerger import RequestFilter
from django_webix.contrib.filter.models import WebixFilter
from django_webix.contrib.filter.utils.config import is_path_enabled
from django_webix.contrib.filter.utils.json_converter import get_JSON_for_DB
from django_webix.utils.filters import from_dict_to_qset
from django_webix.utils.lookups import check_lookups, get_filter_paths


class DjangoAdvancedOTFWebixFilter(RequestFilter):
    PARAM = "OTFFILTER"

    def filter_queryset(self, queryset: QuerySet, **kwargs) -> QuerySet:
        otf_filter = self.get_param(self.PARAM)
        if otf_filter not in [None, ""]:
            otf_filter_dict = get_JSON_for_DB(json.loads(otf_filter))
            check_lookups(get_filter_paths(otf_filter_dict), lambda lookup: is_path_enabled(queryset.model, lookup))
            otf_qset = from_dict_to_qset(otf_filter_dict, model=queryset.model)
            queryset = queryset.filter(otf_qset)
        return queryset


class DjangoAdvancedWebixFilter(RequestFilter):

    PARAM = "ADVANCEDFILTER"

    def filter_queryset(self, queryset: QuerySet, **kwargs) -> QuerySet:
        # attention leaflet fails to send the list as usually happens in the GET / PORT param of jquery,
        # so a split is needed
        dwf_ids = self.get_param(self.PARAM)
        if dwf_ids not in [None, ""]:
            dwf_ids = dwf_ids.split(",")
            qs_django_webix_filter = WebixFilter.objects.filter(id__in=dwf_ids)
            dwf_qset = Q()
            for django_webix_filter in qs_django_webix_filter:
                # a saved filter was written by a client too
                check_lookups(
                    get_filter_paths(django_webix_filter.filter),
                    lambda lookup: is_path_enabled(queryset.model, lookup),
                )
                dwf_qset &= from_dict_to_qset(django_webix_filter.filter, model=queryset.model)
            queryset = queryset.filter(dwf_qset)
        return queryset
