{% load django_webix_utils %}

{% include "django_webix/include/utils/inline_rows.js" %}

function get_ids_input_prefix(empty_form, totalForms, placeholder) {
    var ids = []
    $.each(empty_form.getChildViews(), function (i, el) {
        ids = ids.concat(get_ids_input_prefix(el, totalForms, placeholder));
        if ((el.config !== undefined) && (el.config.name !== undefined) && (el.config.id !== undefined)) { // name only for input items
            new_id = el.config.id.replace(placeholder || "__prefix__", '' + totalForms);
            // a field of the empty nested row: it gets its rules when its row is added
            if (new_id.indexOf("__nested_prefix__") === -1) {
                ids.push(new_id);
            }
        }
    });
    return ids
}

/**
 * Returns a copy of the empty form with an integer id instead of __prefix__
 *
 * The nested inlines of the new row are drawn from the copies kept for the empty row.
 *
 * @param empty_form
 * @param totalForms integer
 * @param form_id [Optional]
 * @param placeholder [Optional] index placeholder of the empty form: __nested_prefix__ for the nested rows
 * @returns {Array} new inline form
 */
function create_inline(empty_form, totalForms, form_id, placeholder) {
    placeholder = placeholder || "__prefix__";
    // duplicate form from empty_form
    var new_config = JSON.parse(JSON.stringify(empty_form.config).split(placeholder).join('' + totalForms));
    new_config.__proto__ = undefined;
    new_config.hidden = false;
    // asked for with Add: a row to fill, which takes a position even while empty (see dw_renumber_rows)
    new_config.dw_added = true;
    if ((empty_form.config.header!=undefined)&&(empty_form.config.header!=false)) { // only for stacked
        new_config.header = empty_form.config.header(); // it's a function!
    }
    new_config.id = new_config.id.replace('empty_form', totalForms + '-inline');
    $$(form_id).addView(new_config);
    // an accordion with one open item at a time closes the row added when it settles: the row added is the one to fill
    if ($$(form_id).config.multi === false) {
        webix.delay(function () {
            if ($$(new_config.id) != undefined) {
                $$(new_config.id).expand();
            }
        });
    }
    dw_nested_create(empty_form, totalForms);
    // rule
    var fields_ids = get_ids_input_prefix(empty_form, totalForms, placeholder);
    $.each(fields_ids, function (i, field_id) {
        add_rule(field_id);
    })
}


{% comment %}
==================================================================== nested inlines
   The rows of an inline can have inlines of their own, drawn inside the row or in a
   hidden window opened by a button of the row. create_inline copies the empty row as
   JSON, which drops the functions: the commands of a nested inline call functions by
   name, and the nested inlines of the empty row are kept as JSON by dw_nested_block
   and dw_nested_window, to be drawn for every row added.

   A window is not inside the form: its body is a form of its own, registered by the
   id of the main form, so that save, validation, server errors and the wizard see it.
   The windows are destroyed with the main form.
==========================================================================
{% endcomment %}

{# kept across the loads of the page: the entry of a form goes away with the form #}
var dw_nested = dw_nested || {};

/**
 * Nested inlines of a main form: the copies of the empty row and the forms of the windows
 *
 * @param form_id id of the main form
 */
function dw_nested_of(form_id) {
    // the inlines are drawn before this file is run: the variable above can still be undefined
    dw_nested = dw_nested || {};
    if (dw_nested[form_id] === undefined) {
        dw_nested[form_id] = {blocks: {}, windows: {}, forms: []};
        if ($$(form_id) != undefined) {
            $$(form_id).attachEvent("onDestruct", function () {
                $.each(dw_nested[form_id].forms, function (i, nested_form_id) {
                    if ($$(nested_form_id) != undefined) {
                        $$(nested_form_id).getTopParentView().destructor();
                    }
                });
                delete dw_nested[form_id];
            });
        }
    }
    return dw_nested[form_id];
}

/**
 * Forms of the windows of the nested inlines of a main form
 *
 * @param form_id id of the main form
 */
function dw_nested_forms(form_id) {
    var forms = [];
    if (typeof dw_nested === "undefined" || dw_nested === undefined || dw_nested[form_id] === undefined) {
        return forms;
    }
    $.each(dw_nested[form_id].forms, function (i, nested_form_id) {
        if ($$(nested_form_id) != undefined) {
            forms.push($$(nested_form_id));
        }
    });
    return forms;
}

/**
 * Id of the main form of a view, also from inside the window of a nested inline
 *
 * @param view
 */
function dw_main_form_id(view) {
    var form = view.getFormView();
    return form.config.dw_main_form || form.config.id;
}

/**
 * Draws a nested inline in its container. The one of the empty row is only kept.
 *
 * @param form_id id of the main form
 * @param container_id
 * @param config
 */
function dw_nested_block(form_id, container_id, config) {
    if (container_id.indexOf("__prefix__") !== -1) {
        dw_nested_of(form_id).blocks[container_id] = JSON.stringify(config);
        return;
    }
    var container = $$(container_id);
    if (container == undefined) {
        console.warn("Container of the nested inline not found", container_id);
        return;
    }
    container.addView(config);
    // the rules of the rows drawn by the server are in the main form: a window validates its own fields
    var nested_form = container.getFormView();
    if (nested_form.config.dw_main_form) {
        var rules = $$(nested_form.config.dw_main_form).config.rules;
        for (var name in nested_form.elements) {
            if (name in rules) {
                nested_form.config.rules[name] = rules[name];
                delete rules[name];
            }
        }
    }
}

/**
 * Creates the hidden window of the nested inlines of a row. The one of the empty row is only kept.
 *
 * @param form_id id of the main form
 * @param spec {id, title, rows}: rows holds the containers of the nested inlines
 */
function dw_nested_window(form_id, spec) {
    var nested = dw_nested_of(form_id);
    if (spec.id.indexOf("__prefix__") !== -1) {
        nested.windows[spec.id] = JSON.stringify(spec);
        return;
    }
    if ($$(spec.id + "-window") != undefined) {
        $$(spec.id + "-window").destructor();
    }
    webix.ui({
        view: "window",
        id: spec.id + "-window",
        modal: true,
        move: true,
        position: "center",
        width: 760,
        {# the height follows the rows, see dw_nested_window_fit #}
        height: 470,
        on: {
            onShow: function () {
                dw_nested_window_fit(spec.id);
            }
        },
        head: {
            cols: [
                {view: "label", label: spec.title},
                {view: "button", type: "icon", icon: "fas fa-times", width: 34, click: function () {
                    dw_nested_window_hide(spec.id);
                }}
            ]
        },
        body: {
            rows: [
                {
                    view: "form",
                    id: spec.id + "-form",
                    dw_main_form: form_id,
                    padding: 10,
                    scroll: "y",
                    // the panels of a stacked inline have no width of their own: the window would shrink to the buttons
                    minWidth: 740,
                    rules: {},
                    elements: spec.rows,
                    on: {
                        onAfterValidation: function (result, value) {
                            if (!result) {
                                var errors = [];
                                for (var item in value) {
                                    errors.push({
                                        "label": this.elements[item].config.label || this.elements[item].config.field_label,
                                        "error": "{{ _("Empty or incorrect value")|escapejs }}"
                                    });
                                }
                                show_errors(errors);
                            }
                        }
                    }
                },
                {
                    padding: 10,
                    cols: [
                        {},
                        {view: "button", type: "form", label: "{{ _("Close")|escapejs }}", width: 110, click: function () {
                            dw_nested_window_hide(spec.id);
                        }}
                    ]
                }
            ]
        }
    });
    nested.forms.push(spec.id + "-form");
    // rows added, paged or opened change the height of the rows while the window is open
    if (typeof ResizeObserver === "function") {
        var observer = new ResizeObserver(function () {
            {# out of the notification, the resize of the window would notify again in the same frame #}
            webix.delay(function () {
                dw_nested_window_fit(spec.id);
            });
        });
        observer.observe($$(spec.id + "-form").$view.querySelector(".webix_scroll_cont"));
        $$(spec.id + "-window").attachEvent("onDestruct", function () {
            observer.disconnect();
        });
    }
}

/**
 * Fits the height of the window of the nested inlines of a row to its rows, up to most of the browser window: then
 * the rows scroll inside the window
 *
 * @param window_prefix prefix of the window: <row prefix>-row-nested
 */
function dw_nested_window_fit(window_prefix) {
    var nested_window = $$(window_prefix + "-window");
    var form = $$(window_prefix + "-form");
    if (nested_window == undefined || form == undefined || !nested_window.isVisible()) {
        return;
    }
    var content = form.$view.querySelector(".webix_scroll_cont");
    if (content === null || content.offsetHeight === 0) {
        return;
    }
    // title bar and Close button take what the window has more than its form
    var height = content.offsetHeight + form.config.padding * 2 + nested_window.$height - form.$height;
    height = Math.min(height, Math.round(window.innerHeight * 0.8));
    if (height !== nested_window.$height) {
        nested_window.define("height", height);
        nested_window.resize();
    }
}

/**
 * Draws the nested inlines of a row just added, from the copies kept for the empty row
 *
 * @param empty_form empty row of the inline
 * @param totalForms index of the new row
 */
function dw_nested_create(empty_form, totalForms) {
    var form_id = dw_main_form_id(empty_form);
    if (typeof dw_nested === "undefined" || dw_nested === undefined || dw_nested[form_id] === undefined) {
        return;
    }
    var nested = dw_nested[form_id];
    var prefix = empty_form.config.id.replace(/-empty_form$/, "") + "-__prefix__-";
    for (var window_id in nested.windows) {
        if (window_id.indexOf(prefix) === 0) {
            dw_nested_window(form_id, JSON.parse(nested.windows[window_id].split("__prefix__").join('' + totalForms)));
        }
    }
    for (var container_id in nested.blocks) {
        if (container_id.indexOf(prefix) !== 0) {
            continue;
        }
        var new_container_id = container_id.split("__prefix__").join('' + totalForms);
        var nested_prefix = new_container_id.replace(/-group-container$/, "");
        dw_nested_block(form_id, new_container_id, JSON.parse(nested.blocks[container_id].split("__prefix__").join('' + totalForms)));
        // the rows of the new nested inline, drawn from the empty row
        dw_rows_of($$(nested_prefix + "-form")).forEach(function (row) {
            delete_trigger(dw_row_base(row.config.id));
            $.each(get_ids_input_prefix(row, totalForms), function (i, field_id) {
                add_rule(field_id);
            });
        });
        dw_nested_rows(nested_prefix);
    }
}

/**
 * Wires the rows of a nested inline drawn in the page, as tabular.js does for an inline of the first level: rows
 * dragged into place, shown a page at a time, brought into view by a refused save. It reads what the rows can do
 * from the block, so that the nested inline of a row added gets it too.
 *
 * @param prefix prefix of the nested inline
 */
function dw_nested_rows(prefix) {
    var layout = $$(prefix + "-form");
    if (layout == undefined || layout.config.dw_rows === undefined) {
        return;
    }
    var options = layout.config.dw_rows;
    if (options.sortable_field) {
        dw_make_sortable(prefix + "-form", options.sortable_field, options.step);
    }
    if (options.panel || options.per_page) {
        dw_register_inline_rows(prefix + "-form", options.per_page, prefix + "-pager-label");
    }
    if (options.per_page) {
        dw_paginate_inline(prefix + "-form", options.per_page, prefix + "-pager-label");
    }
}

/**
 * Adds a row to a nested inline: the Add button of a nested inline, called by name
 *
 * @param prefix prefix of the nested inline
 */
function dw_nested_add(prefix) {
    var empty_form = $$(prefix + "-empty_form");
    var totalForms = $$("id_" + prefix + "-TOTAL_FORMS");
    var maxNumForms = $$("id_" + prefix + "-MAX_NUM_FORMS");
    if (empty_form == undefined || totalForms == undefined) {
        console.warn("Nested inline not found", prefix);
        return;
    }
    var number = parseInt(totalForms.getValue());
    create_inline(empty_form, number, prefix + "-form", "__nested_prefix__");
    delete_trigger(prefix + "-" + number);
    // as the Add of the first level: the row takes the last position and is shown on the last page
    var options = $$(prefix + "-form").config.dw_rows || {};
    if (options.sortable_field) {
        dw_bind_row_drag(prefix + "-form", prefix + "-" + number + "-inline", options.sortable_field, options.step);
        dw_renumber_rows(prefix + "-form", options.sortable_field, options.step);
    }
    if (options.per_page) {
        dw_show_last_page(prefix + "-form", options.per_page, prefix + "-pager-label");
    }
    totalForms.setValue(number + 1);
    if (maxNumForms.getValue() !== '' && (maxNumForms.getValue() - totalForms.getValue()) <= 0) {
        $$(prefix + "-add").hide();
    }
    dw_nested_count_refresh($$(prefix + "-" + number + "-inline"));
}

/**
 * Opens the window of the nested inlines of a row
 *
 * @param window_prefix prefix of the window: <row prefix>-row-nested
 */
function dw_nested_window_open(window_prefix) {
    if ($$(window_prefix + "-window") != undefined) {
        $$(window_prefix + "-window").show();
    }
}

/**
 * Hides the window of the nested inlines of a row: its fields stay in the page and are sent with the form
 *
 * @param window_prefix prefix of the window: <row prefix>-row-nested
 */
function dw_nested_window_hide(window_prefix) {
    if ($$(window_prefix + "-window") != undefined) {
        $$(window_prefix + "-window").hide();
    }
    dw_nested_count_set($$(window_prefix + "-button"));
}

/**
 * Rows of a nested inline with data: the saved rows and the new rows filled, without the rows marked for deletion
 *
 * @param prefix prefix of the nested inline
 */
function dw_nested_rows_count(prefix) {
    var count = 0;
    dw_rows_of($$(prefix + "-form")).forEach(function (row) {
        var delete_field = $$("id_" + dw_row_base(row.config.id) + "-DELETE");
        if (delete_field != undefined && delete_field.getValue() === "2") {
            return;
        }
        if (dw_row_filled(prefix, row)) {
            count += 1;
        }
    });
    return count;
}

/**
 * Writes the number of the nested rows in the button or in the header of a row
 *
 * @param view button of the window or stacked item of the row, with nested_prefixes and nested_names
 */
function dw_nested_count_set(view) {
    if (view == undefined || view.config.nested_prefixes === undefined) {
        return;
    }
    var counts = [];
    $.each(view.config.nested_prefixes, function (i, prefix) {
        counts.push(dw_nested_rows_count(prefix) + " " + view.config.nested_names[i]);
    });
    if (view.config.view === "button") {
        view.setValue("<i class='fas fa-pen'></i> " + counts.join(", "));
        return;
    }
    var badge = view.$view.querySelector(".dw_nested_count");
    if (badge !== null) {
        badge.innerHTML = counts.join(", ");
    }
}

/**
 * True when a view is in a row with nested inlines or in the window of its nested inlines
 *
 * @param view
 */
function dw_nested_inside(view) {
    while (view) {
        if (view.config.nested_prefixes !== undefined || view.config.dw_main_form !== undefined) {
            return true;
        }
        view = view.getParentView();
    }
    return false;
}

/**
 * Shows a field of a nested row: opens its window, its tab and its panels
 *
 * @param form form of the field: the main form or the form of a window
 * @param name name of the field
 */
function dw_nested_reveal(form, name) {
    if (form.config.dw_main_form) {
        form.getTopParentView().show();
    }
    if (typeof form_validate_show_invalid === "function") {
        form_validate_show_invalid(form, [name]);
    }
}

/**
 * Writes again the number of the nested rows in the header of the stacked row that holds a nested row
 *
 * @param nested_row
 */
function dw_nested_count_refresh(nested_row) {
    var view = nested_row != undefined ? nested_row.getParentView() : null;
    while (view) {
        if (view.config.nested_prefixes !== undefined) {
            dw_nested_count_set(view);
            return;
        }
        view = view.getParentView();
    }
}

/**
 * Writes again the number of the rows of an inline in the badge of its tab: the rows with data, as the server and
 * the header of a row with nested inlines count them
 *
 * @param prefix prefix of the inline
 */
function dw_inline_count_refresh(prefix) {
    var layout = $$(prefix + "-form");
    var form = layout != undefined ? layout.getFormView() : undefined;
    if (form == undefined) {
        return;
    }
    var tabbars = form.queryView({view: "tabbar"}, "all");
    // the tab of the inline is the one of the container that holds it
    var view = layout.getParentView();
    while (view && view !== form) {
        for (var i = 0; i < tabbars.length; i++) {
            var option = tabbars[i].getOption(view.config.id);
            if (option && typeof option.value === "string") {
                option.value = option.value.replace(/<strong>\d+<\/strong>/, "<strong>" + dw_nested_rows_count(prefix) + "</strong>");
                tabbars[i].refresh();
                return;
            }
        }
        view = view.getParentView();
    }
}

/**
 * True when the delete box of a row is checked
 *
 * @param row_prefix prefix of the row with its number: chapters-1
 */
function dw_delete_checked(row_prefix) {
    var delete_field = $$("id_" + row_prefix + "-DELETE");
    return delete_field != undefined && (delete_field.getValue() === "2" || String(delete_field.getValue()).toLowerCase() === "true");
}

/**
 * True when the form of a window holds the nested rows of a row marked for deletion: they are not saved
 *
 * @param nested_form form of the window of a row
 */
function dw_nested_form_deleted(nested_form) {
    return dw_delete_checked(nested_form.config.id.replace(/-row-nested-form$/, ""));
}

/**
 * Turns off, or back on, the rules of the nested rows of a row when its delete box changes, in the main form and in
 * the windows. A nested row marked for deletion by itself keeps its rules off.
 *
 * @param form_id id of the main form
 * @param row_prefix prefix of the row with its number and a dash: chapters-1-
 * @param rule key of the rule after the prefix of the row: paragraphs-__prefix__-title
 * @param deleted true when the row is marked for deletion
 */
function dw_nested_rules_toggle(form_id, row_prefix, rule, deleted) {
    var parts = rule.split("__prefix__");
    var escape_regex = function (text) {
        return text.replace(/[.*+?^$()|[\]\\]/g, "\\$&");
    };
    var key_regex = new RegExp("^" + escape_regex(row_prefix + parts[0]) + "(\\d+)" + escape_regex(parts[1]) + "$");
    $.each([$$(form_id)].concat(dw_nested_forms(form_id)), function (i, form) {
        if (form == undefined) {
            return;
        }
        var removed_rules = form._removed_inline_rules = form._removed_inline_rules || {};
        var rules = deleted ? form.config.rules : removed_rules;
        for (var key in rules) {
            var match = key_regex.exec(key);
            if (match === null) {
                continue;
            }
            if (deleted) {
                removed_rules[key] = rules[key];
                delete rules[key];
            } else if (!dw_delete_checked(row_prefix + parts[0] + match[1])) {
                form.config.rules[key] = rules[key];
                delete rules[key];
            }
        }
    });
}


/**
 * Function to add rules to input fields on change
 *
 * Filling a field turns on the rules of its inline row. Checking the delete box turns them
 * off and remembers which rules were there; unchecking it restores only those. A row marked
 * for deletion never gets rules back: a new row starts without rules, and adding them on
 * delete made it required and blocked the form submit.
 *
 * @param field_id field id to add onChange event
 */
function add_rule(field_id) {
    if ($$(field_id) == undefined) {
        console.warn('Config field error', field_id);
        return;
    }
    $$(field_id).attachEvent("onChange", function () {
        var prefix = /^id_(.*)-\d+-.*$/.exec(this.config.id)[1];
        var number = /^.*-(\d+)-.*$/.exec(this.config.id)[1];
        // a row filled or marked for deletion: the numbers of the rows follow it, in its tab and in the header of its row
        dw_inline_count_refresh(prefix);
        dw_nested_count_refresh($$(prefix + "-" + number + "-inline"));
        // the form that holds the field: a nested row in a window has the form of the window
        var form = this.getFormView();
        if (form == undefined) {
            {# without the form there are no rules to update: the change can arrive when it is gone #}
            console.warn("Form not found for the rules of", this.config.id);
            return;
        }
        // a nested row of a row marked for deletion is not saved: it has no rules either
        var row = /^(.*-\d+)-/.exec(prefix);
        var deleted = dw_delete_checked(prefix + "-" + number) || (row !== null && dw_delete_checked(row[1]));
        var removed_rules = form._removed_inline_rules = form._removed_inline_rules || {};

        // rules that start with prefix-__prefix__-, with __prefix__ replaced by the inline number. The prefix of a
        // nested row holds the number of its row too: chapters-3-paragraphs looks for chapters-__prefix__-paragraphs
        var search = prefix.replace(/-\d+-/g, "-__prefix__-") + "-__prefix__-";
        var rules = findValueByPrefix(_prefix_rules, search);
        for (var rule in rules) {
            // the rules of the nested rows start with the prefix of their row too: they follow its delete box
            if (rule.substring(search.length).indexOf("__prefix__") !== -1) {
                if (this.config.id.match("-DELETE$")) {
                    dw_nested_rules_toggle(dw_main_form_id(this), prefix + "-" + number + "-", rule.substring(search.length), deleted);
                }
                continue;
            }
            var new_key = prefix + "-" + number + "-" + rule.substring(search.length);
            if (deleted) {
                if (new_key in form.config.rules) {
                    removed_rules[new_key] = form.config.rules[new_key];
                    delete form.config.rules[new_key];
                }
            } else if (this.config.id.match("-DELETE$")) {
                if (new_key in removed_rules) {
                    form.config.rules[new_key] = removed_rules[new_key];
                    delete removed_rules[new_key];
                }
            } else {
                form.config.rules[new_key] = rules[rule];
            }
        }
    });
}


/**
 * Function to add delete event
 *
 * @param prefix inline prefix to add delete click event to delete an inline
 */
function delete_trigger(prefix) {
    if ($$(prefix + "-DELETE-icon")!=undefined) {
        // a row sent back marked for deletion (the page drawn again with the errors) looks as its trash leaves it
        if (dw_delete_checked(prefix)) {
            webix.html.addCss($$(prefix + "-inline").getNode(), "deleted-inline");
        }
        $$(prefix + "-DELETE-icon").attachEvent("onItemClick", function () {
            if ($$("id_" + prefix + "-DELETE").getValue() === "") {
                webix.html.addCss($$(prefix + "-inline").getNode(), "deleted-inline");
                $$("id_" + prefix + "-DELETE").setValue("2");
            } else {
                webix.html.removeCss($$(prefix + "-inline").getNode(), "deleted-inline");
                $$("id_" + prefix + "-DELETE").setValue("");
            }
            // a nested row: the header of its row counts it
            dw_nested_count_refresh($$(prefix + "-inline"));
        });
    }
}


/**
 * Marks the fields rejected by the server, like the client validation does
 *
 * Each field error carries the name of its element, inline prefix included. An error with no
 * field, or on a field that is not in the layout, stays only in the message. The server text
 * becomes the invalidMessage only when the element keeps room for it (bottomPadding), otherwise
 * it would cover the input. The mark goes away when the user changes the field or, for a file
 * or image field, picks a file.
 *
 * @param form_id webix id of the form
 * @param errors server errors, [{label, error, name}]
 */
function mark_server_errors(form_id, errors) {
    var form = $$(form_id);
    if (form == undefined) {
        console.warn('Form not found, server errors not marked', form_id);
        return;
    }
    var revealed = false;
    $.each(errors, function (i, item) {
        var target = form;
        var input = item.name ? form.elements[item.name] : undefined;
        // the field of a nested row in a window is in the form of the window
        $.each(item.name && input == undefined ? dw_nested_forms(form_id) : [], function (j, nested_form) {
            if (input == undefined && nested_form.elements[item.name] != undefined) {
                target = nested_form;
                input = nested_form.elements[item.name];
            }
        });
        if (input == undefined || input._server_error) {
            return;
        }
        input._server_error = true;
        target.markInvalid(item.name, input.config.bottomPadding ? item.error : true);
        // a nested row can be in a closed panel or in a window: the first one is shown
        if (!revealed && dw_nested_inside(input.getParentView())) {
            revealed = true;
            dw_nested_reveal(target, item.name);
        }
        var clear_mark = function () {
            target.markInvalid(item.name, false);
        };
        input.attachEvent("onChange", clear_mark);
        // the uploader of file and image fields sends no onChange when the user picks a file
        input.attachEvent("onAfterFileAdd", clear_mark);
    });
}


/**
 * Returns a dict with inline rules
 *
 * @param object
 * @param prefix
 */
function findValueByPrefix(object, prefix) {
    var result = {}
    for (var property in object) {
        if (object.hasOwnProperty(property) && property.toString().match("^" + prefix)) {
            result[property] = object[property]
        }
    }
    return result;
}


function delete_attachment(webix_id_block, webix_id_button) {
    // a timeout because the click happens before the change of the toggle...
    setTimeout(function () {
        if ($$(webix_id_button) != undefined && $$(webix_id_block) != undefined) {
            var uploader = $$(webix_id_button.slice(0, -"_clean".length));
            if (uploader == undefined || uploader.files == undefined) {
                uploader = null;
            }
            if ($$(webix_id_button).getValue() == 1) {
                webix.html.addCss($$(webix_id_block).getNode(), "deleted-inline");
                // the last gesture wins: a file chosen before the trash is not sent, it is set aside
                if (uploader != null) {
                    uploader.dw_files_removed = [];
                    uploader.files.data.each(function (item) {
                        uploader.dw_files_removed.push(item.file);
                    });
                    uploader.files.clearAll();
                }
            } else {
                webix.html.removeCss($$(webix_id_block).getNode(), "deleted-inline");
                // the trash taken back: the file set aside comes back, unless another file was chosen meanwhile
                if (uploader != null && uploader.dw_files_removed != undefined && uploader.files.count() == 0) {
                    uploader.dw_files_removed.forEach(function (file) {
                        uploader.addFile(file);
                    });
                }
                if (uploader != null) {
                    uploader.dw_files_removed = [];
                }
            }
        }
    }, 100);
}


function image_add(uploader_id) {
}
