{% extends "django_webix/include/toolbar_form_save.js" %}

{% block post_form_data %}
    // Save opens no other step: nothing is sent
    if ({{ webix_wizard.prefix }}wizard_step_next != null) {
        form_data.append('_step_next', {{ webix_wizard.prefix }}wizard_step_next);
    }
    // the skips asked by the page and the direction of the move
    var skip_data = {{ webix_wizard.prefix }}wizard_skip_data();
    for (var skip_key in skip_data) {
        form_data.append(skip_key, skip_data[skip_key]);
    }
    form_data.append('_version', '{{ webix_wizard.version }}');
    // the step page of the answer sets it again: an answer that is not a step leaves it null
    var url_step_sent = {{ webix_wizard.prefix }}wizard_url_step;
    {{ webix_wizard.prefix }}wizard_url_step = null;
{% endblock %}

{% block save_success %}
    // the warnings of the step: the page and its state stay as they are until the user answers
    if ($$('popup_form_warnings_win') != undefined) {
        {{ webix_wizard.prefix }}wizard_url_step = url_step_sent;
        // "Continue anyway" clicks again the button that sent the step: a step template without it sends from here
        if ($$(webix.storage.local.get("last_button_click")) == undefined) {
            $$('warnings_ok').define("click", function () {
                webix.storage.local.put("{{ form.webix_id }}_warnings_accepted", true);
                $$('popup_form_warnings_win').destructor();
                {% if '_gotolist=true' in extra_params_button %}{{ webix_wizard.prefix }}wizard_save_gotolist();{% else %}{{ webix_wizard.prefix }}wizard_save();{% endif %}
            });
        }
    }
    // an answer that is not a step: Finish went where the wizard ends, Save to the list
    if ({{ webix_wizard.prefix }}wizard_url_step == null) {
        {% if '_gotolist=true' in extra_params_button %}
            {{ webix_wizard.prefix }}wizard_url_step = "{{ webix_wizard.url_gotolist|escapejs }}";
        {% else %}
            if ({{ webix_wizard.prefix }}wizard_step_next == '_finish') {
                {{ webix_wizard.prefix }}wizard_url_step = "{{ webix_wizard.url_finish|escapejs }}";
            }
        {% endif %}
    }
    {{ webix_wizard.prefix }}wizard_replace_state();
    // the same step back with its errors keeps its inline tab: another step has its own tabs
    if (active_tab != undefined && $$('{{ webix_wizard.prefix }}wizard-steps') != undefined && $$('{{ webix_wizard.prefix }}wizard-steps').getValue() == '{{ webix_wizard.step.id }}') {
        if ($$('{{ form.webix_id }}-inlines-tabbar') != undefined && $$('{{ form.webix_id }}-inlines-tabbar').getOption(active_tab)) {
            $$('{{ form.webix_id }}-inlines-tabbar').setValue(active_tab);
        }
    }
{% endblock %}

{% block save_error %}
    if ($$('{{ webix_overlay_container_id }}') !== undefined && $$('{{ webix_overlay_container_id }}') !== null && $$('{{ webix_overlay_container_id }}').hideOverlay !== undefined)
        $$('{{ webix_overlay_container_id }}').hideOverlay();
    else if ($$('{{ webix_container_id }}') !== undefined && $$('{{ webix_container_id }}') !== null && $$('{{ webix_container_id }}').hideOverlay !== undefined)
        $$('{{ webix_container_id }}').hideOverlay();
    webix_ajax_error_alert(jqXHR, textStatus);
{% endblock %}
