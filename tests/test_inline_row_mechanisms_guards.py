"""
Extra tests for the mechanisms of commit 6d592233 (MR 466) and for a fourth defect found
while reviewing it, complementing the suite already in `tests/test_inline_row_mechanisms.py`
(694 lines, 44 tests: covers header/row/panel/formset/JS with node in depth). What is left
here is only what that suite did not cover: a `sortable_field` that does not name a real
field, the possibility that `webix_element` overrides keys reserved by the framework, the DB
query cost that `panel_fields` adds per row, and a query per row that `get_elements` used to
run just to write the label of an already-chosen related record.

The tests below used to document the defects the review found; now that they are fixed, the
same tests prove the fix (red without it, green with it).
"""

import json

import pytest
from django import forms as django_forms
from django.core.exceptions import ImproperlyConfigured
from django.db import connection
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from django_webix.forms import WebixForm, WebixModelForm, WebixTabularInlineFormSet
from tests.app_name.models import Author, Book, Chapter, InlineModel, InlineStackedModel, MyModel


class ChapterForm(WebixModelForm):
    class Meta:
        model = Chapter
        fields = ["number", "title"]


class TypoSortableChapterInline(WebixTabularInlineFormSet):
    """`sortable_field` has a typo: "numer" instead of "number"."""

    model = Chapter
    form_class = ChapterForm
    sortable_field = "numer"


@pytest.mark.django_db
def test_sortable_field_naming_a_missing_field_raises_improperlyconfigured():
    """
    A ``sortable_field`` that does not name any field of the form must be reported right
    away, not accepted in silence: before the fix the handle still showed up on the row,
    giving the illusion of a drag that works.

    On the JS side, ``dw_renumber_rows`` looks up ``$$("id_<row>-numer")``: it finds
    nothing and writes the position nowhere (see ``inline_rows.js:189-192``, where the
    missing input is a silent no-op). The fix moves the failure to the moment the row is
    built: ``get_elements`` raises ``ImproperlyConfigured`` instead of producing an orphan
    handle.
    """
    request = RequestFactory().get("/")
    formset = TypoSortableChapterInline(Book, request, Book(), {}, None).construct_formset()
    form = formset.forms[0]
    with pytest.raises(ImproperlyConfigured, match="numer"):
        form.get_elements


def test_widget_cannot_override_the_field_name_and_id():
    """
    ``webix_element`` is applied with a plain ``el.update(deepcopy(...))``: before the fix
    there was no key blacklist, and a widget that (by mistake, e.g. a dict copied from
    another field) included ``name``/``id`` took over those keys too, which are the
    framework's own (they identify the field for Django and for Webix). In a real form the
    element would register in Webix under the same name as ``other_field``, and the two
    fields would end up fighting over the same slot at submit time (Webix's form.elements
    is a map by name, the last one registered wins). The fix fails the form build right
    away instead of producing that collision.
    """

    class HijackingWidget(django_forms.TextInput):
        webix_element = {"name": "other_field", "id": "id_other_field", "view": "text"}

    class VictimForm(WebixForm):
        real_field = django_forms.CharField(widget=HijackingWidget, required=False)
        other_field = django_forms.CharField(required=False)

    with pytest.raises(ImproperlyConfigured) as exc_info:
        VictimForm().get_elements
    assert "id" in str(exc_info.value)
    assert "name" in str(exc_info.value)


@pytest.mark.django_db
def test_panel_fields_no_longer_doubles_the_queries_per_row():
    """
    Before the fix, the template called ``inline_form.as_webix`` and, when ``panel_fields``
    is set, also ``inline_form.as_webix_panel`` as two independent template lookups:
    Django shares nothing between the two, so ``get_elements`` (which for a ForeignKey
    field counts the queryset and fetches the current choice) was rebuilt twice per row
    instead of once. The fix makes them share a single build
    (``as_webix_row_and_panel``): the proof here is on DB queries, with the same scenario
    the review measured (40 rows, one ForeignKey field).
    """

    class StackedRowForm(WebixModelForm):
        class Meta:
            model = InlineStackedModel
            fields = ["textfield", "inlinemodel"]

    class PlainStackedInline(WebixTabularInlineFormSet):
        model = InlineStackedModel
        form_class = StackedRowForm
        extra = 0

    class PanelStackedInline(WebixTabularInlineFormSet):
        model = InlineStackedModel
        form_class = StackedRowForm
        panel_fields = ["textfield"]
        extra = 0

    my_model = MyModel.objects.create(field="x", email="x@test.it", floatfield=1.0, decimalfield=1.0, integerfield=1)
    for i in range(5):
        InlineModel.objects.create(inline_field="im-%s" % i, my_model=my_model)
    row_count = 40
    for _ in range(row_count):
        InlineStackedModel.objects.create(my_model=my_model)

    request = RequestFactory().get("/")

    with CaptureQueriesContext(connection) as captured:
        formset = PlainStackedInline(MyModel, request, my_model, {}, None).construct_formset()
        render_to_string("django_webix/include/edit_inline/tabular.js", {"inline": formset})
    plain_queries = len(captured.captured_queries)

    with CaptureQueriesContext(connection) as captured:
        formset = PanelStackedInline(MyModel, request, my_model, {}, None).construct_formset()
        render_to_string("django_webix/include/edit_inline/tabular.js", {"inline": formset})
    panel_queries = len(captured.captured_queries)

    # Before the fix panel_queries was almost double plain_queries (get_elements rebuilt
    # twice per row). After the fix the two paths share one build: a small margin is still
    # expected, since the panel row exists at all, but it must not approach a doubling.
    assert (
        panel_queries <= plain_queries * 1.2
    ), "panel_fields must no longer double the queries: without=%d with=%d" % (plain_queries, panel_queries)


@pytest.mark.django_db
def test_model_choice_initial_label_no_longer_needs_a_query():
    """
    Before the fix, ``get_elements`` ran ``field.queryset.get(...)`` for every
    ForeignKey field that had an initial value, just to write the label of the
    already-chosen row (``forms.py:1079`` before this fix, flagged while
    reviewing this same MR). For a non-autocomplete field the dropdown already
    fetches the whole related table right there, so the label of the current
    selection is (very likely) already among the choices just built: a row with
    an initial set should therefore cost the very same queries as a row
    without one.
    """

    class _AuthorForm(WebixForm):
        author = django_forms.ModelChoiceField(queryset=Author.objects.all(), required=False)

    for i in range(5):
        Author.objects.create(name="author-%s" % i)
    chosen = Author.objects.first()

    with CaptureQueriesContext(connection) as captured:
        _AuthorForm(initial={"author": chosen.pk}).get_elements
    with_initial = len(captured.captured_queries)

    with CaptureQueriesContext(connection) as captured:
        _AuthorForm().get_elements
    without_initial = len(captured.captured_queries)

    assert with_initial == without_initial, "an initial set must not add a query: with=%d without=%d" % (
        with_initial,
        without_initial,
    )


@pytest.mark.django_db
def test_model_choice_initial_instance_needs_no_query_even_with_autocomplete():
    """
    When ``initial`` already is the related instance (a case the review flagged as a
    likely free source), no lookup is needed at all: not even in the autocomplete
    branch, where there is no dropdown to lift the label from and a query used to
    be the only way to get it.
    """

    class _AutocompleteAuthorForm(WebixForm):
        author = django_forms.ModelChoiceField(queryset=Author.objects.all(), required=False)

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.min_count_suggest = 0  # force the autocomplete branch regardless of table size

    Author.objects.create(name="on-disk-author")  # gives count=1 > min_count_suggest=0
    author = Author(pk=999, name="in-memory-author")  # never saved: a query would raise DoesNotExist

    element = _AutocompleteAuthorForm(initial={"author": author}).get_elements["author"]
    assert element["initial"]["value"] == "in-memory-author"
    assert element["suggest"]["body"]["data"][0]["value"] == "in-memory-author"


@pytest.mark.django_db
def test_model_choice_initial_excluded_by_filter_still_raises():
    """
    Not every id an initial carries is among the field's choices: a row a filter
    excludes must keep failing loudly exactly as before (this is the case the
    review's fix instructions called out explicitly), not be silently accepted
    just because the query that used to catch it was removed.
    """
    kept = Author.objects.create(name="kept")
    excluded = Author.objects.create(name="excluded")

    class _FilteredAuthorForm(WebixForm):
        author = django_forms.ModelChoiceField(queryset=Author.objects.exclude(pk=excluded.pk), required=False)

    # A real row (visible if queried without the filter), just not one this field's
    # queryset can see: the label lookup, whichever it ends up being, must reject it.
    with pytest.raises(ValueError):
        _FilteredAuthorForm(initial={"author": excluded.pk}).get_elements

    # The control case still works, to make sure the exclusion above is what is being
    # tested and not some unrelated breakage.
    element = _FilteredAuthorForm(initial={"author": kept.pk}).get_elements["author"]
    assert element["initial"]["value"] == "kept"


@pytest.mark.django_db
def test_model_choice_to_field_name_label_is_not_the_pk():
    """
    ``to_field_name`` can point at a field other than the primary key (the review
    flagged this explicitly): the label lookup, wherever it draws from, must key
    on that field and not silently fall back to the pk.
    """
    book = Book.objects.create(title="Dune", author=Author.objects.create(name="Herbert"), isbn="9780441013593")

    class _IsbnBookForm(WebixForm):
        book = django_forms.ModelChoiceField(queryset=Book.objects.all(), to_field_name="isbn", required=False)

    element = _IsbnBookForm(initial={"book": book.isbn}).get_elements["book"]
    assert element["initial"]["id"] == book.isbn
    assert element["initial"]["value"] == "Dune"


@pytest.mark.django_db
def test_panel_stacked_inline_40_rows_with_initial_costs_as_much_as_without():
    """
    Same scenario the review measured for the query cost of ``panel_fields`` (40
    rows of ``InlineStackedModel``, one ForeignKey field, extra=0): here every row
    also carries an initial value for that field, which is the ordinary case when
    editing existing rows and exactly what made ``get_elements`` pay a query per
    row before this fix. Giving every row a real choice must not cost more than
    leaving the field empty.
    """

    class StackedRowForm(WebixModelForm):
        class Meta:
            model = InlineStackedModel
            fields = ["textfield", "inlinemodel"]

    class PlainStackedInline(WebixTabularInlineFormSet):
        model = InlineStackedModel
        form_class = StackedRowForm
        extra = 0

    my_model = MyModel.objects.create(field="x", email="x@test.it", floatfield=1.0, decimalfield=1.0, integerfield=1)
    references = [InlineModel.objects.create(inline_field="im-%s" % i, my_model=my_model) for i in range(5)]
    request = RequestFactory().get("/")

    # foreign_default defaults to the InlineModel with id 1, which PostgreSQL does not have once
    # the sequence has moved on: the rows would fail the constraint check of the teardown
    for i in range(40):
        InlineStackedModel.objects.create(my_model=my_model, foreign_default=None)
    with CaptureQueriesContext(connection) as captured:
        formset = PlainStackedInline(MyModel, request, my_model, {}, None).construct_formset()
        render_to_string("django_webix/include/edit_inline/tabular.js", {"inline": formset})
    without_initial = len(captured.captured_queries)

    InlineStackedModel.objects.all().delete()
    for i in range(40):
        InlineStackedModel.objects.create(
            my_model=my_model, inlinemodel=references[i % len(references)], foreign_default=None
        )
    with CaptureQueriesContext(connection) as captured:
        formset = PlainStackedInline(MyModel, request, my_model, {}, None).construct_formset()
        render_to_string("django_webix/include/edit_inline/tabular.js", {"inline": formset})
    with_initial = len(captured.captured_queries)

    # Before the fix this scenario measured without=139, with=181 (one extra query per
    # row, roughly): a small margin covers rounding, not a query-per-row regression.
    assert (
        with_initial <= without_initial + 5
    ), "an initial FK on every row must not cost ~1 query per row: " "without=%d with=%d" % (
        without_initial,
        with_initial,
    )


@pytest.mark.django_db
def test_le_righe_nascoste_dalla_paginazione_restano_nel_form_data():
    """
    Il submit (``toolbar_form_save.js``) itera ``value.elements`` e fa
    ``form_data.append(elementAttributes.name, el.getValue())`` per ognuno, senza nessun
    filtro su visibilita'. Qui la prova e' che il template di submit non introduce un
    filtro di questo tipo: se qualcuno lo aggiungesse in futuro (es. per "ottimizzare" il
    payload), le righe fuori pagina o dentro un pannello chiuso smetterebbero di essere
    salvate senza che nessun test esistente se ne accorga.
    """
    js = render_to_string("django_webix/include/toolbar_form_save.js", {"form": ChapterForm()})
    assert "isVisible" not in js, "un filtro di visibilita' qui farebbe perdere le righe fuori pagina"
    assert "form_data.append(elementAttributes.name, el.getValue())" in js


@pytest.mark.django_db
def test_label_ostile_nel_campo_non_viene_scappata_html_ma_e_preesistente():
    """
    Non e' un difetto introdotto da questa MR: la label di un campo finisce nel JSON del
    form con json.dumps (che scappa la sintassi JS, non l'HTML), esattamente come faceva
    prima del commit. Qui si documenta il comportamento con una prova, cosi' resta scritto
    da qualche parte invece che nella sola nota di review.
    """

    class InjForm(WebixForm):
        campo = django_forms.CharField(label="<img src=x onerror=alert(1)>", required=False)

    rendered = InjForm().as_webix()
    parsed = json.loads("[" + rendered + "]")
    assert parsed[0]["label"] == "<img src=x onerror=alert(1)>"


def test_collapsible_group_group_id_non_iniettato_come_html():
    """collapsible_group non introduce un canale nuovo di escaping rispetto al resto del framework."""
    from django_webix.forms import collapsible_group

    group = collapsible_group("<b>x</b>", [], group_id="mine")
    assert group["rows"][0]["header"] == "<b>x</b>"
