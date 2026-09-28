/**
 * Shows the first invalid field that the user can reach: it switches to its tab and expands its
 * collapsed inline item. A field hidden on purpose (management form, empty form, hidden element)
 * is skipped, only the inactive cells of a multiview are opened.
 *
 * @param form
 * @param names
 */
function form_validate_show_invalid(form, names) {
    for (var i = 0; i < names.length; i++) {
        var el = form.elements[names[i]];
        if (el == undefined) {
            continue;
        }
        var reachable = true;
        var views = [];
        var view = el;
        while (view && view !== form) {
            var parent = view.getParentView();
            if (view.config.hidden && !(parent && parent.getActiveId)) {
                reachable = false;
                break;
            }
            views.push(view);
            view = parent;
        }
        if (!reachable) {
            continue;
        }
        el.show(true);
        $.each(views, function (j, v) {
            if (v.config.collapsed && v.expand) {
                v.expand();
            }
        });
        // a multiview cell shown from inside does not move its tabbar: select the tab too
        $.each(form.queryView({view: "tabbar"}, "all"), function (j, tabbar) {
            $.each(views, function (k, v) {
                if (tabbar.getOption(v.config.id)) {
                    tabbar.setValue(v.config.id);
                }
            });
        });
        return;
    }
}

/**
 * Returns if a form is valid
 *
 * @returns {boolean}
 */
function form_validate(webix_id) {
    var form_data_webix_elements = [];
    form_data_webix_elements.push($$(webix_id));

    var status = true;

    $.each(form_data_webix_elements, function (index, value) {
        // the invalid field can be on a tab the user does not see: collect the names to show it
        var invalid = [];
        var event_id = value.attachEvent("onValidationError", function (key) {
            invalid.push(key);
        });
        var valid = value.validate({hidden: true, disabled: true});
        value.detachEvent(event_id);
        if (valid == false) {
            status = false;
            form_validate_show_invalid(value, invalid);
        }
    });

    if (status === false && typeof dw_reveal_invalid_rows === "function") {
        // Hidden elements are validated too, so an inline row on another page or
        // inside a closed panel can refuse the save from out of sight. Webix has
        // just marked what failed: this is the moment to show it to somebody.
        dw_reveal_invalid_rows();
    }

    return status;
}
