{% load i18n %}
{% comment %}
==========================================================================
   What a tabular inline row can do beyond holding fields.

   Three independent things, one section each below: a panel that opens under the
   row, rows dragged into place by a handle, and rows shown a page at a time. A
   fourth section brings back into view whatever a refused save is complaining
   about, since the first and the third can hide it.

   Called from outside this file, and nothing else is:
     dw_toggle_panel          the panel button, written by forms.py
     dw_make_sortable         tabular.js, once per inline
     dw_bind_row_drag         tabular.js, for a row added after the page was built
     dw_paginate_inline       tabular.js, and again on every page change
     dw_inline_page_step      the arrows of the pager
     dw_show_last_page        tabular.js, after the Add button
     dw_register_inline_rows  tabular.js, for an inline that hides rows
     dw_reveal_invalid_rows   toolbar_form_validate.js, when a save is refused

   No template literals anywhere in here: responses served as application/javascript
   go through jsmin, which does not know the backtick, so an apostrophe inside one
   truncates the file and a // swallows the line.
==========================================================================
{% endcomment %}

{# The inlines are drawn before this file is run: what they register while the page is built must be kept. #}
var dw_inline_pages = {};
var dw_inline_rows_config = dw_inline_rows_config || {};
{# Open panels, kept apart by inline: closing "the others" must not reach across. #}
var dw_known_panels = {};
{# The row being dragged. Not in the drag context of webix, which replaces that context #}
{# wholesale once $drag has returned: whatever $drag writes into it is gone by the time #}
{# $dragIn and $drop read it back. One drag at a time in a browser, so one variable. #}
var dw_dragging_row = null;

{# ============================================================ shared helpers #}

/** The row id without its "-inline" tail, which is the prefix every input of that row carries. */
function dw_row_base(row_id) {
    return row_id.replace(/-inline$/, "");
}

/** The real rows of an inline: not the management form, not the empty one. */
function dw_rows_of(layout) {
    var rows = [];
    if (layout === undefined || layout === null) {
        return rows;
    }
    var children = layout.getChildViews();
    for (var i = 0; i < children.length; i++) {
        var id = children[i].config.id;
        if (typeof id === "string" && id.match(/-inline$/) && id.indexOf("empty_form") === -1) {
            rows.push(children[i]);
        }
    }
    return rows;
}

function dw_each_row(layout, callback) {
    dw_rows_of(layout).forEach(callback);
}

/**
 * True when a row has data: a saved row, or a new row with a visible field filled.
 * Without the count of the saved rows in the page every row is taken as saved.
 */
function dw_row_filled(prefix, row) {
    var initial = $$("id_" + prefix + "-INITIAL_FORMS");
    if (initial === undefined) {
        return true;
    }
    if (parseInt(dw_row_base(row.config.id).substring(prefix.length + 1)) < parseInt(initial.getValue())) {
        return true;
    }
    return row.queryView(function (view) {
        return view.config.name !== undefined && !view.config.hidden;
    }, "all").some(function (view) {
        var value = view.getValue();
        return value !== "" && value !== null && value !== undefined;
    });
}

/** Where a view sits among the children of its layout, or -1. */
function dw_view_index(layout, view_id) {
    var children = layout.getChildViews();
    for (var i = 0; i < children.length; i++) {
        if (children[i].config.id === view_id) {
            return i;
        }
    }
    return -1;
}

{% comment %}
===================================================================== 1. panel
   A row can keep part of itself in a second row underneath, opened by a button.
   One panel at a time inside an inline, the way the Django admin behaves.
==========================================================================
{% endcomment %}

/** Show or hide the panel of a row. Hidden is not absent: its fields keep being posted. */
function dw_toggle_panel(panel_id) {
    var panel = $$(panel_id);
    if (panel === undefined) {
        return;
    }
    var group = dw_remember_panel(panel_id);
    if (panel.isVisible()) {
        panel.hide();
    } else {
        dw_close_other_panels(panel_id, group);
        panel.show();
    }
}

/** Which inline a panel belongs to: two inlines on a page must not close each other's panels. */
function dw_panel_group(panel_id) {
    var view = $$(panel_id);
    // Walked up rather than counted: a row that carries a panel is one level deeper
    // than a plain one, and a fixed number of steps would land on the row itself.
    for (var step = 0; step < 6 && view !== undefined && view !== null; step++) {
        var id = view.config !== undefined ? view.config.id : undefined;
        if (typeof id === "string" && id.match(/-form$/)) {
            return id;
        }
        view = view.getParentView !== undefined ? view.getParentView() : null;
    }
    return panel_id;
}

/** Track an open panel, so the next one opened in the same inline can close it. */
function dw_remember_panel(panel_id) {
    var group = dw_panel_group(panel_id);
    if (dw_known_panels[group] === undefined) {
        dw_known_panels[group] = {};
    }
    dw_known_panels[group][panel_id] = true;
    return group;
}

function dw_close_other_panels(panel_id, group) {
    var panels = dw_known_panels[group] || {};
    for (var id in panels) {
        var other = $$(id);
        if (other === undefined) {
            delete panels[id];
        } else if (id !== panel_id && other.isVisible()) {
            other.hide();
        }
    }
}

{% comment %}
================================================================== 2. dragging
   Webix reorders rows natively only inside a datatable, so a layout of rows is
   wired by hand: a handle to grab, every other row a place to land on, and the
   ordering field rewritten from the order left on screen.
==========================================================================
{% endcomment %}

/** Wire every row of an inline. */
function dw_make_sortable(layout_id, order_field, step) {
    var layout = $$(layout_id);
    if (layout === undefined || typeof webix.DragControl === "undefined") {
        return;
    }
    dw_rows_of(layout).forEach(function (row) {
        dw_bind_row_drag(layout_id, row.config.id, order_field, step);
    });
}

/** Wire one row, so a row added after the page was built can be wired on its own. */
function dw_bind_row_drag(layout_id, row_id, order_field, step) {
    var row = $$(row_id);
    var handle = $$(dw_row_base(row_id) + "-row-handle");
    if (row === undefined || handle === undefined) {
        return;
    }
    webix.DragControl.addDrag(handle.$view, {
        $drag: function () {
            dw_dragging_row = row_id;
            return "<div class='dw_drag_ghost'>&nbsp;</div>";
        }
    });
    row.attachEvent("onDestruct", function () {
        dw_unbind_row_drag(handle.$view, row.$view);
    });
    dw_bind_delete_renumber(layout_id, row_id, order_field, step);
    dw_bind_fill_renumber(layout_id, row_id, order_field, step);
    webix.DragControl.addDrop(row.$view, {
        $dragIn: function (source, target) {
            if (dw_dragging_row === null || dw_dragging_row === row_id) {
                return false;
            }
            webix.html.addCss(target, "dw_drop_target");
            return true;
        },
        $dragOut: function (source, old_target) {
            webix.html.removeCss(old_target, "dw_drop_target");
        },
        $drop: function (source, target) {
            webix.html.removeCss(target, "dw_drop_target");
            var dragged = dw_dragging_row;
            dw_dragging_row = null;
            var layout = $$(layout_id);
            var moving = dragged !== null ? $$(dragged) : undefined;
            if (dragged === row_id || layout === undefined || moving === undefined) {
                return;
            }
            var landing = dw_view_index(layout, row_id);
            var leaving = dw_view_index(layout, dragged);
            if (landing < 0 || leaving < 0) {
                return;
            }
            if (leaving < landing) {
                // The row is taken out before it is put back, and everything under the
                // hole moves up one: without this a row dragged downwards lands after
                // the row it was dropped on, while upwards it lands before.
                landing -= 1;
            }
            // addView with an existing view moves it instead of building a new one,
            // which is what keeps the inputs and their values alive across the move.
            layout.addView(moving, landing);
            dw_renumber_rows(layout_id, order_field, step);
        }
    });
}

/**
 * Undo what dw_bind_row_drag wired, when the row it was wired to goes away.
 *
 * DragControl offers no documented way of taking a registration back, and both ends
 * of it are written on the node itself, so clearing the node is what frees them.
 */
function dw_unbind_row_drag(handle_node, row_node) {
    if (typeof webix.DragControl.removeDrag === "function") {
        webix.DragControl.removeDrag(handle_node);
        webix.DragControl.removeDrop(row_node);
        return;
    }
    delete handle_node.webix_drag;
    delete row_node.webix_drop;
    delete row_node.webix_master;
}

/** The delete button only marks a row: the ones under it would keep positions built around it. */
function dw_bind_delete_renumber(layout_id, row_id, order_field, step) {
    var icon = $$(dw_row_base(row_id) + "-DELETE-icon");
    if (icon === undefined) {
        return;
    }
    icon.attachEvent("onItemClick", function () {
        dw_renumber_rows(layout_id, order_field, step);
    });
}

/** An extra row filled without Add or a drag takes its position as soon as it has data. */
function dw_bind_fill_renumber(layout_id, row_id, order_field, step) {
    var row = $$(row_id);
    var ordering = $$("id_" + dw_row_base(row_id) + "-" + order_field);
    if (row === undefined || ordering === undefined) {
        return;
    }
    row.queryView(function (view) {
        return view.config.name !== undefined && view !== ordering;
    }, "all").forEach(function (view) {
        view.attachEvent("onChange", function () {
            if (ordering.getValue() === "" || ordering.getValue() === null) {
                dw_renumber_rows(layout_id, order_field, step);
            }
        });
    });
}

/** True when the row was marked for deletion, so it must not take a position. */
function dw_row_is_deleted(row) {
    var node = row.getNode();
    return node !== undefined && node !== null && node.className.indexOf("deleted-inline") !== -1;
}

/**
 * Write the position of every row into its ordering field.
 *
 * Read off the layout and not off where the row was dropped: what gets saved has to
 * be the order on screen, whatever webix ended up doing with the views.
 */
function dw_renumber_rows(layout_id, order_field, step) {
    var layout = $$(layout_id);
    if (layout === undefined) {
        return;
    }
    var prefix = layout_id.replace(/-form$/, "");
    var position = 0;
    dw_rows_of(layout).forEach(function (row) {
        if (dw_row_is_deleted(row)) {
            return;
        }
        // An extra row left empty is not saved: a position would be a value, which
        // turns its rules on and refuses the save over a row nobody asked for.
        if (!row.config.dw_added && !dw_row_filled(prefix, row)) {
            return;
        }
        position += step;
        var input = $$("id_" + dw_row_base(row.config.id) + "-" + order_field);
        if (input !== undefined) {
            input.setValue(position);
        }
    });
}

{% comment %}
=================================================================== 3. paging
   Only how many rows are on screen together changes: every row is still built,
   still validated and still posted.
==========================================================================
{% endcomment %}

function dw_paginate_inline(layout_id, per_page, label_id) {
    var layout = $$(layout_id);
    if (layout === undefined || !per_page) {
        return;
    }
    dw_inline_pages = dw_inline_pages || {};
    dw_register_inline_rows(layout_id, per_page, label_id);
    var rows = dw_rows_of(layout);
    var pages = Math.max(1, Math.ceil(rows.length / per_page));
    var current = Math.min(dw_inline_pages[layout_id] || 0, pages - 1);
    dw_inline_pages[layout_id] = current;
    for (var i = 0; i < rows.length; i++) {
        if (Math.floor(i / per_page) === current) {
            rows[i].show();
        } else {
            rows[i].hide();
        }
    }
    var label = $$(label_id);
    if (label !== undefined) {
        label.setHTML(
            "{{_("Rows")|escapejs}} " +
            (rows.length ? current * per_page + 1 : 0) +
            " - " +
            Math.min((current + 1) * per_page, rows.length) +
            " {{_("of")|escapejs}} " +
            rows.length
        );
        dw_toggle_pager(label, pages);
    }
}

/** Move by whole pages, or straight to the last one, staying inside the pages that exist. */
function dw_inline_page_step(layout_id, per_page, label_id, step) {
    var layout = $$(layout_id);
    if (layout === undefined || !per_page) {
        return;
    }
    var pages = Math.max(1, Math.ceil(dw_rows_of(layout).length / per_page));
    var wanted = step === null ? pages - 1 : (dw_inline_pages[layout_id] || 0) + step;
    dw_inline_pages[layout_id] = Math.min(Math.max(wanted, 0), pages - 1);
    dw_paginate_inline(layout_id, per_page, label_id);
}

/** Where a row just added is waiting to be filled in. */
function dw_show_last_page(layout_id, per_page, label_id) {
    dw_inline_page_step(layout_id, per_page, label_id, null);
}

/** One page is no choice at all: the toolbar would take room and offer nothing. */
function dw_toggle_pager(label, pages) {
    var pager = label.getParentView !== undefined ? label.getParentView() : null;
    // Somebody who moved the label out of the pager keeps their own layout.
    if (pager === null || pager === undefined || pager.config === undefined) {
        return;
    }
    if (pager.config.css !== "dw_inline_pager" || pager.isVisible() === pages > 1) {
        return;
    }
    if (pages > 1) {
        pager.show();
    } else {
        pager.hide();
    }
}

{% comment %}
====================================================== 4. what a refusal hides
   A form validates its hidden elements too, so a row waiting on another page, or a
   field inside a closed panel, holds the whole form back while nothing on screen
   says why. Searched only once a save comes back refused: while the page is being
   built nothing has been validated yet.
==========================================================================
{% endcomment %}

function dw_register_inline_rows(layout_id, per_page, label_id) {
    dw_inline_rows_config = dw_inline_rows_config || {};
    dw_inline_rows_config[layout_id] = {per_page: per_page || 0, label_id: label_id || ""};
}

function dw_reveal_invalid_rows() {
    for (var layout_id in dw_inline_rows_config) {
        dw_reveal_invalid_rows_of(layout_id);
    }
}

function dw_reveal_invalid_rows_of(layout_id) {
    var layout = $$(layout_id);
    if (layout === undefined) {
        delete dw_inline_rows_config[layout_id];
        return;
    }
    var options = dw_inline_rows_config[layout_id];
    var rows = dw_rows_of(layout);
    var first = -1;
    for (var i = 0; i < rows.length; i++) {
        if (!dw_has_invalid(rows[i])) {
            continue;
        }
        if (first < 0) {
            first = i;
        }
        var panel_id = dw_row_base(rows[i].config.id) + "-row-panel";
        var panel = $$(panel_id);
        if (panel !== undefined && !panel.isVisible() && dw_has_invalid(panel)) {
            panel.show();
            dw_remember_panel(panel_id);
        }
    }
    if (first >= 0 && options.per_page) {
        dw_inline_pages[layout_id] = Math.floor(first / options.per_page);
        dw_paginate_inline(layout_id, options.per_page, options.label_id);
    }
}

/** True when this view, or anything inside it, was marked invalid by the last validation. */
function dw_has_invalid(view) {
    if (view === undefined || view === null) {
        return false;
    }
    if (view.config !== undefined && view.config.invalid) {
        return true;
    }
    if (view.getChildViews === undefined) {
        return false;
    }
    var children = view.getChildViews();
    for (var i = 0; i < children.length; i++) {
        if (dw_has_invalid(children[i])) {
            return true;
        }
    }
    return false;
}
