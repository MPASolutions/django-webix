"""The page master checkbox of the lists: the question to extend the selection, translated and with its numbers.

The template runs in node against a stand-in of webix and of a datatable with 2 rows on the page out of 50.
"""

import json
import shutil
import subprocess

import pytest
from django.template.loader import render_to_string
from django.utils import translation

NODE_HARNESS = """
var window = globalThis;
var asked = null;
var webix = {
    ui: {datafilter: {masterCheckbox: {}}},
    extend: function (target, source) {
        for (var key in source) { if (!(key in target)) target[key] = source[key]; }
        return target;
    },
    confirm: function (config) { asked = config; }
};
function $$(id) { return id === "books_select_all_checkbox" ? {getValue: function () { return 0; }} : undefined; }
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the master checkbox js")
@pytest.mark.parametrize(
    "language, text",
    [
        ("en", "You selected only the 2 elements of this page. Do you want to select all 50 filtered elements?"),
        ("it", "Hai selezionato solo 2 elementi di questa pagina. Vuoi selezionare tutti 50 elementi filtrati?"),
    ],
)
def test_extend_selection_question_is_translated_with_its_numbers(language, text):
    """The user checks the rows of the page: the question to select all is in the language and has the numbers"""
    click_master = """
var master = {
    config: {id: "books_datatable"},
    view_count: 2,
    view_count_total: 50,
    getColumnConfig: function () { return {checkValue: 1, uncheckValue: 0}; },
    count: function () { return 2; },
    data: {each: function (callback) { callback({id: 1}); callback({id: 2}); }},
    callEvent: function () {},
    refresh: function () {}
};
var node = {getElementsByTagName: function () { return [{}]; }};
webix.ui.datafilter.pageMasterCheckbox.refresh(master, node, {columnId: "checkbox_action", checked: false});
node.onclick.call(node);
console.log(JSON.stringify(asked.text));
"""
    with translation.override(language):
        source = NODE_HARNESS + render_to_string("django_webix/include/utils/_page_master_checkbox.js") + click_master
    result = subprocess.run(["node", "-e", source], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == text
