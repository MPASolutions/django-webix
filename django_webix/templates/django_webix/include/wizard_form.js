{% load django_webix_utils i18n %}

{# After the form and out of the blocks a step template overrides: the step never loses its save #}
{% include "django_webix/include/toolbar_form_validate.js" %}

/**
 * Sends the step on screen to the server, which then opens the step in wizard_step_next
 */
function {{ webix_wizard.prefix }}wizard_save() {
    {% include "django_webix/include/wizard_save.js" %}
}

{% if webix_wizard.save_each_step %}
    /**
     * Sends the step on screen to the server, which then opens the list: Save of the generic views
     */
    function {{ webix_wizard.prefix }}wizard_save_gotolist() {
        {% include "django_webix/include/wizard_save.js" with extra_params_button='_gotolist=true' %}
    }
{% endif %}

// A form not drawn (objects that block the step) has nothing to track: the steps bar only navigates
if ($$('{{ form.webix_id }}') != undefined) {
    // The values on screen now are the clean ones: Next sends the step only when the user changes something
    $$('{{ form.webix_id }}').setDirty();
    {% if webix_wizard.refused %}
        // The server refused the values on screen: nothing of them is saved or kept, the next click sends them again
        {{ webix_wizard.prefix }}wizard_changed = true;
    {% elif webix_wizard.step.to_check %}
        // A step before this one changed: Next sends the step even without changes, so the server confirms it
        {{ webix_wizard.prefix }}wizard_changed = true;
    {% endif %}
    $$('{{ form.webix_id }}').attachEvent("onChange", function () {
        {{ webix_wizard.prefix }}wizard_changed = true;
    });
    // the nested rows in the windows of the rows: a window added later belongs to a row added, already a change
    $.each(typeof dw_nested_forms === "function" ? dw_nested_forms('{{ form.webix_id }}') : [], function (i, nested_form) {
        nested_form.attachEvent("onChange", function () {
            {{ webix_wizard.prefix }}wizard_changed = true;
        });
        nested_form.queryView({view: "uploader"}, "all").forEach(function (uploader) {
            uploader.attachEvent("onAfterFileAdd", function () {
                {{ webix_wizard.prefix }}wizard_changed = true;
            });
        });
    });
    // a file chosen is a change the form does not see: an uploader is not one of its values
    $$('{{ form.webix_id }}').queryView({view: "uploader"}, "all").forEach(function (uploader) {
        uploader.attachEvent("onAfterFileAdd", function () {
            {{ webix_wizard.prefix }}wizard_changed = true;
        });
    });
}
