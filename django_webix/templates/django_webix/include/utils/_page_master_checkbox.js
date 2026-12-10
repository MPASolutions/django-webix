{% load i18n %}
{% comment %}
Master checkbox that only checks rows of the current page.
Webix built-in masterCheckbox iterates the whole data store. With dynamic JSON
paging Webix keeps in memory the records of every page the user has already
visited, so the built-in master would tick rows that are no longer on screen.
The factory below is idempotent (it returns early if the datafilter is already
registered) so the file is safe to include more than once.
{% endcomment %}
window.__dw_define_page_master_checkbox = function () {
    if (!window.webix || !webix.ui || !webix.ui.datafilter) return;
    if (webix.ui.datafilter.pageMasterCheckbox) return;
    webix.ui.datafilter.pageMasterCheckbox = webix.extend({
        refresh: function (master, node, config) {
            node.onclick = function () {
                this.getElementsByTagName("input")[0].checked = config.checked = !config.checked;
                var column = master.getColumnConfig(config.columnId);
                var checked = config.checked ? column.checkValue : column.uncheckValue;

                var pager_id = master.config.pager;
                var has_pager = !!(pager_id && $$(pager_id));
                var page = has_pager ? master.getPage() : 0;
                var size;
                if (master.config.datafetch) {
                    size = master.config.datafetch;
                } else if (has_pager) {
                    size = $$(pager_id).config.size;
                } else {
                    size = master.count();
                }
                var from = page * size;
                var to = from + size;

                var i = 0;
                master.data.each(function (obj) {
                    if (obj && i >= from && i < to) {
                        obj[config.columnId] = checked;
                        master.callEvent("onCheck", [obj.id, config.columnId, checked]);
                        master.refresh(obj.id);
                    }
                    i += 1;
                });

                {% comment %}
                When the current page is only a subset of the full filtered result
                set (dynamic JSON paging), checking the page master leaves the rows
                of the other pages unselected. The "select all" button is easy to
                miss, so prompt the user explicitly to extend the selection to every
                filtered record. The view_prefix is derived from the datatable id
                because this datafilter factory is shared by every list view.
                {% endcomment %}
                if (checked && master.view_count_total != undefined && master.view_count != undefined && master.view_count_total > master.view_count) {
                    var view_prefix = master.config.id.replace(/datatable$/, "");
                    var select_all = $$(view_prefix + "select_all_checkbox");
                    if (select_all && select_all.getValue() != 1) {
                        {# _("...") would look up the text with every % doubled: blocktrans keeps the translation, the numbers go in the placeholders #}
                        {% blocktrans with page="__page__" total="__total__" asvar prompt_template %}You selected only the {{ page }} elements of this page. Do you want to select all {{ total }} filtered elements?{% endblocktrans %}
                        var prompt_text = "{{ prompt_template|escapejs }}";
                        prompt_text = prompt_text.replace("__page__", master.view_count).replace("__total__", master.view_count_total);
                        webix.confirm({
                            title: "{{ _("Extend selection")|escapejs }}",
                            text: prompt_text,
                            ok: "{{ _("Select all")|escapejs }} " + master.view_count_total,
                            cancel: "{{ _("Keep current page")|escapejs }}",
                            callback: function (result) {
                                if (result) {
                                    select_all.setValue(1);
                                    var update_counter = window[view_prefix + "update_counter"];
                                    if (typeof update_counter === "function") {
                                        update_counter();
                                    }
                                }
                            }
                        });
                    }
                }
            };
        },
        render: function (master, config) {
            return "<input type='checkbox' " + (config.checked ? "checked='1'" : "") + ">";
        },
        {% comment %}
        Change the master checkbox visual state without touching any row.
        The built-in check() / uncheck() of masterCheckbox would also iterate every
        loaded row and apply the new state, which is not what we want when the call
        comes from a row check/uncheck event.
        {% endcomment %}
        pageMasterVisual: function (master, contentId, checked) {
            var cols = master.config.columns || [];
            for (var c = 0; c < cols.length; c++) {
                var header = cols[c].header;
                if (!header) continue;
                var rows = (header.length !== undefined && typeof header !== "string") ? header : [header];
                for (var h = 0; h < rows.length; h++) {
                    var cell = rows[h];
                    if (cell && cell.contentId === contentId) {
                        cell.checked = checked;
                    }
                }
            }
            var content = master.getHeaderContent(contentId);
            if (content && typeof content.setValue === "function") {
                content.setValue(checked ? 1 : 0);
            }
            if (typeof master.refreshColumns === "function") {
                master.refreshColumns();
            }
        }
    }, webix.ui.datafilter.masterCheckbox);
};
window.__dw_define_page_master_checkbox();
