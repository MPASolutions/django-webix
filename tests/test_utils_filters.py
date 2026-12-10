"""Coverage push for django_webix.utils.filters."""

import datetime
import zoneinfo

import pytest
from django.db.models import Q
from django_webix.utils.filters import combo_with_icontains_filter, decode_text_filters, from_dict_to_qset
from tests.app_name.models import Book


class TestDecodeTextFilters:
    def test_none_returns_none(self):
        assert decode_text_filters(None) is None

    def test_dict_passthrough(self):
        d = {"a": "1"}
        assert decode_text_filters(d) == d

    def test_valid_json_string(self):
        assert decode_text_filters('{"a": "1"}') == {"a": "1"}

    def test_invalid_json_returns_none(self):
        assert decode_text_filters("{not json") is None

    def test_unexpected_type_returns_none(self):
        assert decode_text_filters(123) is None
        assert decode_text_filters([1, 2]) is None


class TestComboWithIcontainsFilter:
    def test_options_branch(self):
        widget = {"options": [{"id": 1, "value": "x"}]}
        out = combo_with_icontains_filter(widget)
        assert out["view"] == "combo"
        assert out["options"]["filter"] == "filter_icontains"
        assert out["options"]["body"]["data"] == [{"id": 1, "value": "x"}]

    def test_suggest_branch(self):
        widget = {"suggest": {"body": {}}}
        out = combo_with_icontains_filter(widget)
        assert out["suggest"]["filter"] == "filter_icontains"

    def test_no_options_no_suggest_passthrough(self):
        widget = {"foo": "bar"}
        assert combo_with_icontains_filter(widget) == {"foo": "bar"}


@pytest.mark.django_db
class TestFromDictToQset:
    def test_empty_dict_returns_empty_q(self):
        q = from_dict_to_qset({}, Book)
        assert q == Q()

    def test_simple_path_val(self):
        q = from_dict_to_qset({"path": "title", "val": "X"}, Book)
        assert q == Q(title="X")

    def test_exact_in_to_in(self):
        q = from_dict_to_qset({"path": "id__exact_in", "val": "1,2,3"}, Book)
        assert q == Q(id__in=["1", "2", "3"])

    def test_isnull_boolean_cast(self):
        data = {
            "operator": "AND",
            "qsets": [{"path": "author__isnull", "val": "true"}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(author__isnull=True)

    def test_isnull_false_cast(self):
        data = {
            "operator": "AND",
            "qsets": [{"path": "author__isnull", "val": "false"}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(author__isnull=False)

    def test_boolean_field_cast_via_traversal(self):
        # Path with __ triggers field traversal so BooleanField cast runs.
        data = {
            "operator": "AND",
            "qsets": [{"path": "is_reading__exact", "val": "true"}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(is_reading__exact=True)

    def test_and_combination(self):
        data = {
            "operator": "AND",
            "qsets": [
                {"path": "title", "val": "X"},
                {"path": "isbn", "val": "Y"},
            ],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(title="X") & Q(isbn="Y")

    def test_or_combination(self):
        data = {
            "operator": "OR",
            "qsets": [
                {"path": "title", "val": "X"},
                {"path": "isbn", "val": "Y"},
            ],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(title="X") | Q(isbn="Y")

    def test_negate(self):
        data = {
            "operator": "AND",
            "negate": True,
            "qsets": [{"path": "title", "val": "X"}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == ~Q(Q(title="X"))

    def test_empty_qsets_bypass(self):
        data = {"operator": "AND", "qsets": []}
        q = from_dict_to_qset(data, Book)
        assert q == Q()

    def test_nested_qsets(self):
        data = {
            "operator": "AND",
            "qsets": [
                {"path": "title", "val": "X"},
                {
                    "operator": "OR",
                    "qsets": [
                        {"path": "isbn", "val": "A"},
                        {"path": "isbn", "val": "B"},
                    ],
                },
            ],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(title="X") & (Q(isbn="A") | Q(isbn="B"))

    def test_range_dict_start_only(self):
        data = {
            "operator": "AND",
            "qsets": [
                {"path": "published_year__range", "val": {"start": "2000", "end": None}},
            ],
        }
        q = from_dict_to_qset(data, Book)
        # parse('2000') -> datetime(2000, ...)
        assert "published_year__gte" in str(q)

    def test_range_dict_end_only(self):
        data = {
            "operator": "AND",
            "qsets": [
                {"path": "published_year__range", "val": {"start": None, "end": "2020-01-15"}},
            ],
        }
        q = from_dict_to_qset(data, Book)
        assert "published_year__lte" in str(q)

    def test_range_dict_both(self):
        data = {
            "operator": "AND",
            "qsets": [
                {"path": "published_year__range", "val": {"start": "2000-01-01", "end": "2020-12-31"}},
            ],
        }
        q = from_dict_to_qset(data, Book)
        s = str(q)
        assert "published_year__gte" in s and "published_year__lte" in s

    def test_exact_in_inside_qsets(self):
        data = {
            "operator": "AND",
            "qsets": [{"path": "id__exact_in", "val": "10,20"}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(id__in=["10", "20"])

    def test_exact_in_list_passthrough(self):
        data = {
            "operator": "AND",
            "qsets": [{"path": "id__exact_in", "val": [1, 2, 3]}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(id__in=[1, 2, 3])

    def test_fk_path_traversal(self):
        data = {
            "operator": "AND",
            "qsets": [{"path": "author__name", "val": "Italo"}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(author__name="Italo")

    def test_m2m_path_traversal(self):
        data = {
            "operator": "AND",
            "qsets": [{"path": "genres__name", "val": "Fiction"}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(genres__name="Fiction")

    def test_reverse_fk_path(self):
        data = {
            "operator": "AND",
            "qsets": [{"path": "chapters__number", "val": 1}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(chapters__number=1)

    def test_field_not_exist_path(self):
        data = {
            "operator": "AND",
            "qsets": [{"path": "nope__zzz", "val": "x"}],
        }
        q = from_dict_to_qset(data, Book)
        assert q == Q(nope__zzz="x")


@pytest.mark.django_db
class TestRangeEndDay:
    """The end of a date range includes that whole day and never the following one."""

    @staticmethod
    def _range(path, start, end):
        return {"operator": "AND", "qsets": [{"path": path + "__range", "val": {"start": start, "end": end}}]}

    @staticmethod
    def _create(*istanti):
        from tests.app_name.models import MyModel

        tz = zoneinfo.ZoneInfo("Europe/Rome")
        return [
            MyModel.objects.create(
                field=str(i),
                email="a@b.it",
                floatfield=0,
                decimalfield=0,
                integerfield=0,
                datetimefield=datetime.datetime(*i, tzinfo=tz),
            )
            for i in istanti
        ]

    def test_date_annotation_excludes_following_day(self):
        from django.db.models.functions import TruncDate
        from tests.app_name.models import MyModel

        primo, _ = self._create((2018, 1, 2, 10, 0), (2018, 1, 3, 10, 0))
        q = from_dict_to_qset(self._range("as_date", "2018-01-01", "2018-01-02"), MyModel)
        trovati = MyModel.objects.annotate(as_date=TruncDate("datetimefield")).filter(q)
        assert list(trovati) == [primo]

    def test_datetime_end_at_midnight_includes_whole_day_only(self):
        from tests.app_name.models import MyModel

        sera, _ = self._create((2018, 1, 2, 23, 59), (2018, 1, 3, 0, 0))
        q = from_dict_to_qset(
            self._range("datetimefield", "2018-01-01T00:00:00+01:00", "2018-01-02T00:00:00+01:00"), MyModel
        )
        assert list(MyModel.objects.filter(q)) == [sera]


@pytest.mark.django_db
class TestRangePageFormats:
    """
    The dates as the pages send them: serverDateRangeFilter returns strings in webix.i18n.parseFormatStr
    (%Y-%m-%d %H:%i:%s), a Date passed through JSON.stringify becomes UTC with milliseconds.
    """

    rome = zoneinfo.ZoneInfo("Europe/Rome")

    @staticmethod
    def _range(path, start, end):
        return {"operator": "AND", "qsets": [{"path": path + "__range", "val": {"start": start, "end": end}}]}

    def test_webix_string_start(self):
        from tests.app_name.models import MyModel

        q = from_dict_to_qset(self._range("as_date", "2018-01-01 00:00:00", None), MyModel)
        assert q == Q(as_date__gte=datetime.datetime(2018, 1, 1, 0, 0))

    def test_webix_string_end_on_annotation_takes_whole_day(self):
        from tests.app_name.models import MyModel

        q = from_dict_to_qset(self._range("as_date", None, "2018-01-02 00:00:00"), MyModel)
        assert q == Q(as_date__lt=datetime.datetime(2018, 1, 3, 0, 0))

    def test_webix_string_end_on_datefield_includes_day(self):
        from tests.app_name.models import MyModel

        records = [
            MyModel.objects.create(
                field=str(day), email="a@b.it", floatfield=0, decimalfield=0, integerfield=0, datefield=day
            )
            for day in [datetime.date(2018, 1, 2), datetime.date(2018, 1, 3)]
        ]
        q = from_dict_to_qset(self._range("datefield", "2018-01-01 00:00:00", "2018-01-02 00:00:00"), MyModel)
        assert q == Q(datefield__gte=datetime.datetime(2018, 1, 1), datefield__lte=datetime.datetime(2018, 1, 2))
        assert list(MyModel.objects.filter(q)) == records[:1]

    def test_json_date_keeps_instant(self):
        from tests.app_name.models import MyModel

        q = from_dict_to_qset(self._range("datetimefield", "2018-01-01T23:00:00.000Z", None), MyModel)
        assert q == Q(datetimefield__gte=datetime.datetime(2018, 1, 2, 0, 0, tzinfo=self.rome))

    def test_offset_end_at_local_midnight_takes_whole_day(self):
        from tests.app_name.models import MyModel

        q = from_dict_to_qset(self._range("datetimefield", None, "2018-01-02T00:00:00+01:00"), MyModel)
        assert q == Q(datetimefield__lt=datetime.datetime(2018, 1, 3, 0, 0, tzinfo=self.rome))
