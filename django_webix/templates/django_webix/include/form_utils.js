{% load django_webix_utils %}

{% include "django_webix/include/utils/inline_rows.js" %}

function get_ids_input_prefix(empty_form, totalForms) {
    var ids = []
    $.each(empty_form.getChildViews(), function (i, el) {
        ids = ids.concat(get_ids_input_prefix(el, totalForms));
        if ((el.config !== undefined) && (el.config.name !== undefined) && (el.config.id !== undefined)) { // name only for input items
            new_id = el.config.id.replace("__prefix__", '' + totalForms);
            ids.push(new_id);
        }
    });
    return ids
}

/**
 * Returns a copy of the empty form with an integer id instead of __prefix__
 *
 * @param empty_form
 * @param totalForms integer
 * @param form_id [Optional]
 * @returns {Array} new inline form
 */
function create_inline(empty_form, totalForms, form_id) {
    // duplicate form from empty_form
    var new_config = JSON.parse(JSON.stringify(empty_form.config).split("__prefix__").join('' + totalForms));
    new_config.__proto__ = undefined;
    new_config.hidden = false;
    if ((empty_form.config.header!=undefined)&&(empty_form.config.header!=false)) { // only for stacked
        new_config.header = empty_form.config.header(); // it's a function!
    }
    new_config.id = new_config.id.replace('empty_form', totalForms + '-inline');
    $$(form_id).addView(new_config);
    // rule
    var fields_ids = get_ids_input_prefix(empty_form, totalForms);
    $.each(fields_ids, function (i, field_id) {
        add_rule(field_id);
    })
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
        var form = $$("{{ form.webix_id }}");
        if (form == undefined) {
            {# without the form there are no rules to update: the change can arrive when it is gone #}
            console.warn("Form not found for the rules of", this.config.id);
            return;
        }
        var delete_field = $$("id_" + prefix + "-" + number + "-DELETE");
        var deleted = delete_field != undefined && (delete_field.getValue() === "2" || String(delete_field.getValue()).toLowerCase() === "true");
        var removed_rules = form._removed_inline_rules = form._removed_inline_rules || {};

        // rules that start with prefix-__prefix__-, with __prefix__ replaced by the inline number
        var rules = findValueByPrefix(_prefix_rules, prefix + "-__prefix__-");
        for (var rule in rules) {
            var new_key = rule.replace('__prefix__', number);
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
        $$(prefix + "-DELETE-icon").attachEvent("onItemClick", function () {
            if ($$("id_" + prefix + "-DELETE").getValue() === "") {
                webix.html.addCss($$(prefix + "-inline").getNode(), "deleted-inline");
                $$("id_" + prefix + "-DELETE").setValue("2");
            } else {
                webix.html.removeCss($$(prefix + "-inline").getNode(), "deleted-inline");
                $$("id_" + prefix + "-DELETE").setValue("");
            }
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
    $.each(errors, function (i, item) {
        var input = item.name ? form.elements[item.name] : undefined;
        if (input == undefined || input._server_error) {
            return;
        }
        input._server_error = true;
        form.markInvalid(item.name, input.config.bottomPadding ? item.error : true);
        var clear_mark = function () {
            form.markInvalid(item.name, false);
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
    // ho messo un timeout perche il click avviene prima del change del toogle...
    setTimeout(function () {
        if ($$(webix_id_button) != undefined && $$(webix_id_block) != undefined) {
            if ($$(webix_id_button).getValue() == 1) {
                webix.html.addCss($$(webix_id_block).getNode(), "deleted-inline");
            } else {
                webix.html.removeCss($$(webix_id_block).getNode(), "deleted-inline");
            }
        }
    }, 100);
}


function image_add(uploader_id) {
}
