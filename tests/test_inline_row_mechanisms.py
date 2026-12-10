"""
What a tabular inline row can do beyond holding fields.

The drag handle and the panel button are declared by ``get_elements`` and not by
the template, because the tabular header is built from those same elements: one
extra entry on the row alone would shift every heading against the cells below.
That is the thing worth pinning down, so most of what follows checks the row and
the header together.
"""

import json
import os
import shutil
import subprocess
import tempfile

import pytest
from django import forms as django_forms
from django.template.loader import render_to_string
from django.test import RequestFactory
from django_webix.forms import WebixColorInput, WebixForm, WebixModelForm, WebixTabularInlineFormSet, collapsible_group
from tests.app_name.models import Book, Chapter, InlineModel, MyModel


class ChapterForm(WebixModelForm):
    class Meta:
        model = Chapter
        fields = ["number", "title"]


class PlainChapterInline(WebixTabularInlineFormSet):
    model = Chapter
    form_class = ChapterForm


class SortableChapterInline(WebixTabularInlineFormSet):
    model = Chapter
    form_class = ChapterForm
    sortable_field = "number"


class PanelChapterInline(WebixTabularInlineFormSet):
    model = Chapter
    form_class = ChapterForm
    panel_fields = ["title"]


class SortablePanelChapterInline(WebixTabularInlineFormSet):
    model = Chapter
    form_class = ChapterForm
    sortable_field = "number"
    panel_fields = ["title"]
    rows_per_page = 25


def build_formset(inline_class):
    request = RequestFactory().get("/")
    inline = inline_class(Book, request, Book(), {}, None)
    return inline.construct_formset()


def first_form(inline_class):
    return build_formset(inline_class).forms[0]


def element_names(form):
    return list(form.get_elements.keys())


def rendered_row(form):
    """The row as the template writes it, parsed back into python."""
    return json.loads("[" + form.as_webix() + "]")


def visible_element_names(form):
    """The names of the cells that take a column, in the order they are written."""
    return [name for name, el in form.get_elements.items() if not el.get("hidden") and not el.get("in_panel")]


def rendered_tabular(inline_class, parent_model=Book, parent=None):
    """The inline as the tabular template writes it, plus the formset behind it."""
    request = RequestFactory().get("/")
    parent = parent_model() if parent is None else parent
    formset = inline_class(parent_model, request, parent, {}, None).construct_formset()
    return render_to_string("django_webix/include/edit_inline/tabular.js", {"inline": formset}), formset


# ##################################### HANDLE #####################################


@pytest.mark.django_db
def test_without_the_setting_nothing_changes():
    names = element_names(first_form(PlainChapterInline))
    assert not any("handle" in name for name in names)
    assert not any("panel" in name for name in names)


@pytest.mark.django_db
def test_a_sortable_inline_puts_the_handle_first():
    names = element_names(first_form(SortableChapterInline))
    assert names[0].endswith("-row-handle")


@pytest.mark.django_db
def test_the_ordering_field_stops_being_shown_but_keeps_travelling():
    """Hidden is not absent: the number still has to reach the server on save."""
    form = first_form(SortableChapterInline)
    ordering = form.get_elements[form.add_prefix("number")]
    assert ordering["hidden"] is True
    assert ordering["name"] == form.add_prefix("number")


@pytest.mark.django_db
def test_the_handle_takes_a_column_in_the_header_too():
    """The whole point: header and row are built from the same elements."""
    form = first_form(SortableChapterInline)
    header = form.get_tabular_fields_header
    assert list(header.keys())[0].endswith("-row-handle")


@pytest.mark.django_db
def test_the_handle_column_is_as_wide_in_the_header_as_in_the_row():
    form = first_form(SortableChapterInline)
    handle_name = list(form.get_elements.keys())[0]
    assert form.get_elements[handle_name]["width"] == form.handle_width
    assert form.get_tabular_fields_header[handle_name]["width"] == form.handle_width


@pytest.mark.django_db
def test_the_hidden_ordering_field_takes_no_heading():
    form = first_form(SortableChapterInline)
    assert form.add_prefix("number") not in form.get_tabular_fields_header


@pytest.mark.django_db
def test_the_headings_and_the_visible_cells_stay_in_step():
    """One extra cell without its heading is exactly the defect this guards."""
    form = first_form(SortableChapterInline)
    visible = [el for el in rendered_row(form) if not el.get("hidden")]
    assert len(visible) == len(form.get_tabular_fields_header)
    # Counting them is not enough: the same number in another order still shows
    # every value under somebody else's heading.
    assert visible_element_names(form) == list(form.get_tabular_fields_header.keys())


# ###################################### PANEL #####################################


@pytest.mark.django_db
def test_a_panel_field_leaves_the_row():
    form = first_form(PanelChapterInline)
    row_names = [el.get("name") for el in rendered_row(form)]
    assert form.add_prefix("title") not in row_names


@pytest.mark.django_db
def test_a_panel_field_is_rendered_apart_and_keeps_its_name():
    """It stays inside the form, so it keeps being posted while out of sight."""
    form = first_form(PanelChapterInline)
    panel = json.loads("[" + form.as_webix_panel() + "]")
    assert [el["name"] for el in panel] == [form.add_prefix("title")]


@pytest.mark.django_db
def test_a_panel_field_takes_no_heading():
    form = first_form(PanelChapterInline)
    assert form.add_prefix("title") not in form.get_tabular_fields_header


@pytest.mark.django_db
def test_the_panel_button_sits_at_the_end_of_the_row():
    form = first_form(PanelChapterInline)
    assert list(form.get_elements.keys())[-1].endswith("-panel-toggle")


@pytest.mark.django_db
def test_the_button_opens_the_panel_of_its_own_row():
    form = first_form(PanelChapterInline)
    toggle = form.get_elements[list(form.get_elements.keys())[-1]]
    assert form.panel_row_id() in toggle["click"]


@pytest.mark.django_db
def test_two_rows_do_not_share_a_panel():
    """The ids carry the row index, or one button would open somebody else's panel."""
    formset = build_formset(SortablePanelChapterInline)
    ids = {form.panel_row_id() for form in formset.forms}
    assert len(ids) == len(formset.forms)


@pytest.mark.django_db
def test_handle_and_panel_live_together_without_losing_a_heading():
    form = first_form(SortablePanelChapterInline)
    visible = [el for el in rendered_row(form) if not el.get("hidden")]
    assert len(visible) == len(form.get_tabular_fields_header)
    assert visible_element_names(form) == list(form.get_tabular_fields_header.keys())


# ##################################### FORMSET ####################################


@pytest.mark.django_db
def test_the_formset_carries_the_settings_the_template_reads():
    formset = build_formset(SortablePanelChapterInline)
    assert formset.sortable_field == "number"
    assert formset.panel_fields == ["title"]
    assert formset.rows_per_page == 25


@pytest.mark.django_db
def test_an_inline_that_asks_for_nothing_carries_nothing():
    formset = build_formset(PlainChapterInline)
    assert formset.sortable_field is None
    assert formset.rows_per_page is None


# ################################## WIDGET ELEMENT ################################


class _ColourForm(WebixForm):
    shade = django_forms.CharField(widget=WebixColorInput, required=False)


class _PlainForm(WebixForm):
    shade = django_forms.CharField(required=False)


def test_a_widget_can_name_the_view_it_wants():
    element = _ColourForm().get_elements["shade"]
    assert element["view"] == "colorpicker"
    assert element["suggest"]["type"] == "colorselect"


def test_the_same_field_without_that_widget_is_left_alone():
    assert _PlainForm().get_elements["shade"]["view"] == "text"


def test_the_declaration_is_not_shared_between_forms():
    """It lives on the widget class: handing out the same dict would leak edits."""
    first = _ColourForm().get_elements["shade"]
    first["suggest"]["type"] = "tampered"
    assert _ColourForm().get_elements["shade"]["suggest"]["type"] == "colorselect"


def test_the_widget_has_the_last_word_over_the_field_type():
    class _DateColourForm(WebixForm):
        when = django_forms.DateField(widget=WebixColorInput, required=False)

    assert _DateColourForm().get_elements["when"]["view"] == "colorpicker"


# ################################ COLLAPSIBLE GROUP ###############################


def test_a_group_holds_what_it_was_given():
    group = collapsible_group("Advanced", [{"view": "text", "name": "a"}])
    assert group["view"] == "accordion"
    assert group["rows"][0]["header"] == "Advanced"
    assert group["rows"][0]["body"]["rows"] == [{"view": "text", "name": "a"}]


def test_a_group_starts_closed_and_can_be_asked_to_start_open():
    assert collapsible_group("x", [])["collapsed"] is True
    assert collapsible_group("x", [], collapsed=False)["collapsed"] is False


def test_a_group_can_be_named_so_a_script_can_reach_it():
    assert collapsible_group("x", [], group_id="mine")["rows"][0]["id"] == "mine"
    assert "id" not in collapsible_group("x", [])["rows"][0]


def test_the_group_does_not_keep_a_reference_to_the_list_it_was_handed():
    """A caller reusing its list must not find the group rewritten underneath."""
    elements = [{"view": "text"}]
    group = collapsible_group("x", elements)
    elements.append({"view": "checkbox"})
    assert len(group["rows"][0]["body"]["rows"]) == 1


# ################################# USER LIST URL ##################################


def test_the_menu_is_not_pointed_at_a_user_list_that_does_not_exist():
    """
    The menu guards on this being set and then reverses it, so a name that resolves
    nowhere takes the whole dashboard down instead of leaving one entry out. A
    project is free to register its users with enable_url_list = False.
    """
    from django_webix.contrib.admin.sites import AdminWebixSite

    site = AdminWebixSite(name="nowhere")
    site.urls_namespace = "namespace-that-is-not-mounted"
    assert site._get_user_model_list_url() is None


def test_a_user_list_that_does_exist_is_still_pointed_at():
    from django_webix.contrib.admin import site

    assert site._get_user_model_list_url() == "dwadmin:auth.user.list"


# ################################### ROW CONTROLS #################################


@pytest.mark.django_db
def test_the_handle_and_the_button_show_no_text_in_the_heading():
    """Without an explicit empty heading Webix falls back to the column id."""
    form = first_form(SortablePanelChapterInline)
    header = form.get_tabular_fields_header
    assert header[form.row_handle_id()]["header"] == ""
    assert header[form.row_panel_toggle_id()]["header"] == ""


@pytest.mark.django_db
def test_no_heading_anywhere_is_an_id():
    form = first_form(SortablePanelChapterInline)
    for heading in form.get_tabular_fields_header.values():
        assert "id_header" not in json.dumps(heading.get("header", ""))


# ################################## PANEL AND FILES ###############################


class InlineModelFileForm(WebixModelForm):
    class Meta:
        model = InlineModel
        fields = ["inline_field", "filefield"]


class FilePanelInline(WebixTabularInlineFormSet):
    model = InlineModel
    form_class = InlineModelFileForm
    panel_fields = ["filefield"]


@pytest.mark.django_db
def test_a_file_field_can_be_moved_into_the_panel():
    """A file is not in the elements under its own name: it comes as a block."""
    request = RequestFactory().get("/")
    formset = FilePanelInline(MyModel, request, MyModel(), {}, None).construct_formset()
    form = formset.forms[0]
    block_name = "{}_block".format(form.add_prefix("filefield"))
    assert form.get_elements[block_name].get("in_panel") is True
    assert block_name not in form.get_tabular_fields_header


@pytest.mark.django_db
def test_a_file_field_in_the_panel_leaves_the_row_and_is_rendered_apart():
    request = RequestFactory().get("/")
    formset = FilePanelInline(MyModel, request, MyModel(), {}, None).construct_formset()
    form = formset.forms[0]
    assert "filefield" not in json.dumps(rendered_row(form))
    panel = json.loads("[" + form.as_webix_panel() + "]")
    assert [el.get("in_panel") for el in panel] == [True]
    assert "filefield" in json.dumps(panel)


# ################################### ELEMENT COST #################################


@pytest.mark.django_db
def test_the_panel_is_built_from_the_elements_it_was_already_handed():
    """Every rebuild counts a queryset and fetches the current choice, per row."""

    builds = []

    class _CountingForm(ChapterForm):
        @property
        def get_elements(self):
            builds.append(1)
            return super().get_elements

    class _CountingInline(WebixTabularInlineFormSet):
        model = Chapter
        form_class = _CountingForm
        panel_fields = ["title"]

    form = first_form(_CountingInline)
    builds.clear()
    form.as_webix_panel()
    assert len(builds) == 1


# ################################# WHAT THE TEMPLATE WRITES #######################


@pytest.mark.django_db
def test_an_inline_without_a_panel_keeps_the_row_it_always_had():
    """Webix picks the view class off the config keys: rows is another container."""
    js, formset = rendered_tabular(PlainChapterInline)
    assert js.count("body: {") == len(formset.forms) + 1
    assert "-row-panel" not in js


@pytest.mark.django_db
def test_a_row_with_a_panel_stacks_its_two_halves_under_body():
    """
    Under body, and never under rows at the top level of the row.

    Webix consumes a rows/cols array as it builds and leaves a boolean behind in the
    config, while what sits under body stays whole. create_inline duplicates the empty
    row by copying that config, so a row declared with rows came back as an empty
    container: the Add button produced a row of nothing.
    """
    js, formset = rendered_tabular(SortablePanelChapterInline)
    assert js.count("body: {") == len(formset.forms) + 1
    assert formset.forms[0].panel_row_id() in js
    assert formset.empty_form.panel_row_id() in js


@pytest.mark.django_db
def test_the_page_is_not_searched_for_errors_while_it_is_being_built():
    """Nothing can be invalid yet: the search has to wait for a rejected save."""
    js, formset = rendered_tabular(SortablePanelChapterInline)
    assert "dw_open_panels_with_errors" not in js
    assert "dw_show_page_of_first_error" not in js
    assert "dw_register_inline_rows('{}-form', 25, ".format(formset.prefix) in js


def test_a_refused_form_asks_for_the_rows_behind_the_refusal():
    js = render_to_string("django_webix/include/toolbar_form_validate.js")
    assert "dw_reveal_invalid_rows" in js


def test_the_invalid_rows_are_found_by_asking_webix():
    """webix_invalid was never set by anything: the flag on the config is."""
    js = render_to_string("django_webix/include/utils/inline_rows.js")
    assert "webix_invalid" not in js
    assert "config.invalid" in js


# ################################ THE JS, ACTUALLY RUN ############################

NODE_HARNESS = """
// A stand-in for the few Webix pieces inline_rows.js touches, so its behaviour
// can be exercised without a browser.
var dw_test_views = {};

function DwView(config, children) {
    this.config = config;
    this._children = children || [];
    this._hidden = config.hidden === true;
    this._parent = null;
    this._events = {};
    this.$view = {id: config.id, className: ""};
    for (var i = 0; i < this._children.length; i++) {
        this._children[i]._parent = this;
    }
    dw_test_views[config.id] = this;
}
DwView.prototype.getChildViews = function () { return this._children; };
DwView.prototype.getParentView = function () { return this._parent; };
DwView.prototype.isVisible = function () { return !this._hidden; };
DwView.prototype.show = function () { this._hidden = false; };
DwView.prototype.hide = function () { this._hidden = true; };
DwView.prototype.getNode = function () { return this.$view; };
DwView.prototype.setHTML = function (html) { this.html = html; };
DwView.prototype.setValue = function (value) { this.value = value; };
DwView.prototype.getValue = function () { return this.value === undefined ? "" : this.value; };
DwView.prototype.queryView = function (match) {
    var found = [];
    for (var i = 0; i < this._children.length; i++) {
        if (match(this._children[i])) {
            found.push(this._children[i]);
        }
        found = found.concat(this._children[i].queryView(match));
    }
    return found;
};
DwView.prototype.attachEvent = function (name, handler) {
    this._events[name] = this._events[name] || [];
    this._events[name].push(handler);
};
DwView.prototype.callEvent = function (name) {
    var handlers = this._events[name] || [];
    for (var i = 0; i < handlers.length; i++) {
        handlers[i]();
    }
};
DwView.prototype.addView = function (view, index) {
    var at = this._children.indexOf(view);
    if (at >= 0) {
        this._children.splice(at, 1);
    }
    this._children.splice(index, 0, view);
    view._parent = this;
};

function $$(id) { return dw_test_views[id]; }

var webix = {
    html: {addCss: function () {}, removeCss: function () {}, remove: function () {}},
    DragControl: {
        addDrag: function (node, ctrl) { node.webix_drag = ctrl; },
        addDrop: function (node, ctrl) { node.webix_drop = ctrl; }
    }
};

/** An inline laid out the way the tabular template writes it. */
function dw_test_inline(prefix, row_count) {
    new DwView({id: prefix + "-pager", css: "dw_inline_pager"}, [
        new DwView({id: prefix + "-pager-label"})
    ]);
    var children = [new DwView({id: prefix + "-management"})];
    for (var i = 0; i < row_count; i++) {
        var base = prefix + "-" + i;
        var body = new DwView({id: base + "-inline-body"}, [
            new DwView({id: base + "-row-handle"}),
            new DwView({id: "id_" + base + "-number"}),
            new DwView({id: base + "-DELETE-icon"})
        ]);
        var panel = new DwView({id: base + "-row-panel", hidden: true}, [
            new DwView({id: "id_" + base + "-title"})
        ]);
        children.push(new DwView({id: base + "-inline"}, [body, panel]));
    }
    return new DwView({id: prefix + "-form"}, children);
}

function dw_test_child_ids(layout) {
    var ids = [];
    var children = layout.getChildViews();
    for (var i = 0; i < children.length; i++) {
        ids.push(children[i].config.id);
    }
    return ids;
}

/**
 * Drop the row of one prefix onto the row of another, as DragControl would: the drag
 * starts from the handle, through its $drag, and only then the target gets the $drop.
 */
function dw_test_drop(moving_base, target_base) {
    var handle = $$(moving_base + "-row-handle");
    handle.$view.webix_drag.$drag(handle.$view);
    var target = $$(target_base + "-inline");
    target.$view.webix_drop.$drop(null, target.$view);
}

function dw_test_report(data) { console.log(JSON.stringify(data)); }
"""


def run_inline_rows_js(script):
    """Run inline_rows.js against the stand-in above and read back what it reports."""
    source = NODE_HARNESS + render_to_string("django_webix/include/utils/inline_rows.js") + script
    result = subprocess.run(["node", "-e", source], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the inline row js")


@needs_node
def test_a_row_dropped_from_above_lands_where_a_row_dropped_from_below_lands():
    """The moving row is detached before it is put back, and the indexes shift."""
    reported = run_inline_rows_js(
        """
        var down = dw_test_inline("down", 3);
        dw_make_sortable("down-form", "number", 10);
        dw_test_drop("down-0", "down-2");
        var up = dw_test_inline("up", 3);
        dw_make_sortable("up-form", "number", 10);
        dw_test_drop("up-2", "up-0");
        dw_test_report({down: dw_test_child_ids(down), up: dw_test_child_ids(up)});
        """
    )
    assert reported["down"] == ["down-management", "down-1-inline", "down-0-inline", "down-2-inline"]
    assert reported["up"] == ["up-management", "up-2-inline", "up-0-inline", "up-1-inline"]


@needs_node
def test_the_row_a_refused_save_complains_about_is_brought_into_view():
    reported = run_inline_rows_js(
        """
        dw_test_inline("chapters", 3);
        dw_register_inline_rows("chapters-form", 1, "chapters-pager-label");
        dw_paginate_inline("chapters-form", 1, "chapters-pager-label");
        var before = {
            page: dw_inline_pages["chapters-form"],
            panel: $$("chapters-2-row-panel").isVisible()
        };
        $$("id_chapters-2-title").config.invalid = true;
        dw_reveal_invalid_rows();
        dw_test_report({
            before: before,
            page: dw_inline_pages["chapters-form"],
            panel: $$("chapters-2-row-panel").isVisible(),
            row: $$("chapters-2-inline").isVisible()
        });
        """
    )
    assert reported["before"] == {"page": 0, "panel": False}
    assert reported["page"] == 2
    assert reported["panel"] is True
    assert reported["row"] is True


@needs_node
def test_nothing_is_opened_or_paged_when_no_row_was_refused():
    reported = run_inline_rows_js(
        """
        dw_test_inline("chapters", 3);
        dw_register_inline_rows("chapters-form", 1, "chapters-pager-label");
        dw_paginate_inline("chapters-form", 1, "chapters-pager-label");
        dw_reveal_invalid_rows();
        dw_test_report({
            page: dw_inline_pages["chapters-form"],
            panel: $$("chapters-2-row-panel").isVisible()
        });
        """
    )
    assert reported == {"page": 0, "panel": False}


@needs_node
def test_a_panel_closes_the_panels_of_its_own_inline_and_nobody_else_s():
    reported = run_inline_rows_js(
        """
        dw_test_inline("chapters", 2);
        dw_test_inline("reviews", 2);
        dw_toggle_panel("chapters-0-row-panel");
        dw_toggle_panel("reviews-0-row-panel");
        var both = [$$("chapters-0-row-panel").isVisible(), $$("reviews-0-row-panel").isVisible()];
        dw_toggle_panel("chapters-1-row-panel");
        dw_test_report({
            both: both,
            first: $$("chapters-0-row-panel").isVisible(),
            other_inline: $$("reviews-0-row-panel").isVisible(),
            second: $$("chapters-1-row-panel").isVisible()
        });
        """
    )
    assert reported["both"] == [True, True]
    assert reported["first"] is False
    assert reported["other_inline"] is True
    assert reported["second"] is True


@needs_node
def test_the_drag_wiring_goes_away_with_the_row_it_was_wired_to():
    reported = run_inline_rows_js(
        """
        dw_test_inline("chapters", 1);
        dw_make_sortable("chapters-form", "number", 10);
        var wired = {
            drag: $$("chapters-0-row-handle").$view.webix_drag !== undefined,
            drop: $$("chapters-0-inline").$view.webix_drop !== undefined
        };
        $$("chapters-0-inline").callEvent("onDestruct");
        dw_test_report({
            wired: wired,
            drag: $$("chapters-0-row-handle").$view.webix_drag !== undefined,
            drop: $$("chapters-0-inline").$view.webix_drop !== undefined
        });
        """
    )
    assert reported["wired"] == {"drag": True, "drop": True}
    assert reported["drag"] is False
    assert reported["drop"] is False


@needs_node
def test_the_pager_stays_out_of_the_way_while_there_is_one_page():
    reported = run_inline_rows_js(
        """
        dw_test_inline("chapters", 2);
        dw_paginate_inline("chapters-form", 25, "chapters-pager-label");
        var single = $$("chapters-pager").isVisible();
        dw_paginate_inline("chapters-form", 1, "chapters-pager-label");
        dw_test_report({single: single, many: $$("chapters-pager").isVisible()});
        """
    )
    assert reported["single"] is False
    assert reported["many"] is True


@needs_node
def test_a_deleted_row_gives_its_position_back_to_the_rows_below():
    reported = run_inline_rows_js(
        """
        dw_test_inline("chapters", 3);
        dw_make_sortable("chapters-form", "number", 10);
        dw_renumber_rows("chapters-form", "number", 10);
        var before = [
            $$("id_chapters-0-number").value,
            $$("id_chapters-1-number").value,
            $$("id_chapters-2-number").value
        ];
        $$("chapters-1-inline").$view.className = "deleted-inline";
        $$("chapters-1-DELETE-icon").callEvent("onItemClick");
        dw_test_report({
            before: before,
            first: $$("id_chapters-0-number").value,
            last: $$("id_chapters-2-number").value
        });
        """
    )
    assert reported["before"] == [10, 20, 30]
    assert reported["first"] == 10
    assert reported["last"] == 20


@needs_node
@pytest.mark.django_db
def test_the_row_of_every_inline_still_parses_as_javascript():
    """The row is written by two branches of the template: both have to hold up."""
    for inline_class in (PlainChapterInline, SortablePanelChapterInline):
        js, formset = rendered_tabular(inline_class)
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as handle:
            handle.write(js)
        result = subprocess.run(["node", "--check", handle.name], capture_output=True, text=True)
        os.unlink(handle.name)
        assert result.returncode == 0, result.stderr
