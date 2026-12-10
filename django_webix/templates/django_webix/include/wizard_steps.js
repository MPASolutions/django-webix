{% load django_webix_utils i18n %}
{% webix_history_enable as history_enable %}

$$("{{ webix_container_id }}").addView({
    id: '{{ webix_wizard.prefix }}wizard-steps-bar',
    rows: [
        {
            cols: [
                {
                    view: "tabbar",
                    id: '{{ webix_wizard.prefix }}wizard-steps',
                    value: '{{ webix_wizard.step.id }}',
                    tabMinWidth: 120,
                    tooltip: "#tooltip#",
                    options: [
                        {% for step in webix_wizard.steps %}
                            {
                                id: '{{ step.id }}',
                                tooltip: '{{ step.tooltip|escape_webix|escapejs }}',
                                {# the circle holds the number, the check of a done step, the number in red of a step that stopped Finish, the mark of a step to check after a change of a step before it, or the mark of a skipped step: inlines.css colours it #}
                                {% if webix_wizard.step_label == "name" %}
                                    value: '{% if step.done %}<i class="webix_icon fas fa-check"></i> {% elif step.failed %}<i class="webix_icon fas fa-exclamation-circle dw_wizard_step_error"></i> {% elif step.to_check %}<i class="webix_icon fas fa-exclamation-triangle dw_wizard_step_to_check"></i> {% elif step.skipped %}<i class="webix_icon fas fa-forward dw_wizard_step_skipped"></i> {% endif %}{{ step.name|escape_webix|escapejs }}'
                                {% else %}
                                    value: '<span class="dw_wizard_step_number{% if step.done %} dw_wizard_step_done{% elif step.failed %} dw_wizard_step_error{% elif step.to_check %} dw_wizard_step_to_check{% elif step.skipped %} dw_wizard_step_skipped{% endif %}">{% if step.done %}<i class="fas fa-check"></i>{% elif step.to_check and not step.failed %}<i class="fas fa-exclamation"></i>{% elif step.skipped %}<i class="fas fa-forward"></i>{% else %}{{ step.number }}{% endif %}</span>{% if webix_wizard.step_label == "number_name" %} {{ step.name|escape_webix|escapejs }}{% endif %}'
                                {% endif %}
                            },
                        {% endfor %}
                    ],
                    on: {
                        // Every step is a page of its own: the click goes through the save of the step on screen
                        onBeforeTabClick: function (id) {
                            {{ webix_wizard.prefix }}wizard_goto(id);
                            return false;
                        }
                    }
                }
            ]
        },
        {% if webix_wizard.step.help %}
            {
                view: "template",
                height: 28,
                borderless: true,
                template: '{{ webix_wizard.step.help|escape_webix|escapejs }}'
            },
        {% endif %}
        {% if webix_wizard.to_check_notice %}
            {# a step before this one changed: the line stays until the user confirms the step with Next or Finish #}
            {
                view: "template",
                height: 28,
                borderless: true,
                css: "dw_wizard_step_to_check_notice",
                template: '<i class="fas fa-exclamation-triangle"></i> {{ webix_wizard.to_check_notice|escape_webix|escapejs }}'
            }
        {% endif %}
    ]
});

{% for step in webix_wizard.steps %}
    {% if not step.reachable %}
        $$('{{ webix_wizard.prefix }}wizard-steps').disableOption('{{ step.id }}');
    {% endif %}
{% endfor %}

{% if webix_wizard.notice %}
    webix.message({type: "error", expire: 10000, text: '{{ webix_wizard.notice|escape_webix|escapejs }}'});
{% endif %}

var {{ webix_wizard.prefix }}wizard_changed = false;
var {{ webix_wizard.prefix }}wizard_step_next = null;
var {{ webix_wizard.prefix }}wizard_step_forward = false;
var {{ webix_wizard.prefix }}wizard_skips = {};
var {{ webix_wizard.prefix }}wizard_url_step = "{{ webix_wizard.url_step|escapejs }}";

/**
 * Skips a step (skip true) or asks it again (skip false), for example from the onChange of a field of the page. The
 * change goes to the server with the next request of the page: with the step on screen, or alone from a page that has
 * nothing to send. A skipped step does not block the steps after it, Back and Next pass over it and Finish does not
 * write it; the bar still opens it, and filling it asks it again.
 */
function {{ webix_wizard.prefix }}wizard_skip(step_id, skip) {
    {{ webix_wizard.prefix }}wizard_skips[step_id] = skip;
    // the step on screen goes to the server with the next click, carrying the change
    {{ webix_wizard.prefix }}wizard_changed = true;
}

/**
 * The skips asked by the page and the direction of the move, as the server reads them: ids separated by commas
 */
function {{ webix_wizard.prefix }}wizard_skip_data() {
    var skip = [];
    var unskip = [];
    for (var step_id in {{ webix_wizard.prefix }}wizard_skips) {
        if ({{ webix_wizard.prefix }}wizard_skips[step_id]) {
            skip.push(step_id);
        } else {
            unskip.push(step_id);
        }
    }
    var data = {};
    if ({{ webix_wizard.prefix }}wizard_step_forward) {
        data["_step_forward"] = "true";
    }
    if (skip.length > 0) {
        data["_skip"] = skip.join(",");
    }
    if (unskip.length > 0) {
        data["_unskip"] = unskip.join(",");
    }
    return data;
}

/**
 * Sends only the skips (Skip, a page with nothing else to send) and opens the step asked: moving forward, the first
 * step after it that is not skipped. The answer becomes the state of the address bar, as after a step sent.
 */
function {{ webix_wizard.prefix }}wizard_send_skips(step_id) {
    var data = {{ webix_wizard.prefix }}wizard_skip_data();
    data["_skip_only"] = "true";
    data["_step_next"] = step_id;
    data["_version"] = "{{ webix_wizard.version }}";
    {{ webix_wizard.prefix }}wizard_url_step = null;
    load_js("{{ webix_wizard.url_step|escapejs }}", undefined, undefined, "POST", data, undefined, undefined, abortAllPending=true, undefined, undefined, function (data, textStatus) {
        if (textStatus != "success") {
            {{ webix_wizard.prefix }}wizard_url_step = "{{ webix_wizard.url_step|escapejs }}";
            return;
        }
        {{ webix_wizard.prefix }}wizard_replace_state();
    }, undefined, false);
}

/**
 * After a POST of the wizard the state of the address bar becomes the url of the step on screen, with its run, so a
 * reload reopens it: load_js records only the url it sent. Nothing when the answer was not a step of the wizard.
 */
function {{ webix_wizard.prefix }}wizard_replace_state() {
    {% if history_enable %}
        if ({{ webix_wizard.prefix }}wizard_url_step == null) {
            return;
        }
        var tabVal = ($$('main_content_right') != undefined) ? $$('main_content_right').getValue() : null;
        var extra_url = '?state=' + encodeURIComponent({{ webix_wizard.prefix }}wizard_url_step);
        if (tabVal != null) {
            extra_url += '&tab=' + encodeURIComponent(tabVal);
        }
        history.replaceState({lnk: {{ webix_wizard.prefix }}wizard_url_step, tab: tabVal}, '', extra_url);
    {% endif %}
}

/**
 * True when the user changed the step on screen: Webix dirty state of the form, or a change seen by its onChange
 */
function {{ webix_wizard.prefix }}wizard_is_changed() {
    {% if webix_wizard.step.has_form %}
        if ($$('{{ form.webix_id }}') != undefined && $$('{{ form.webix_id }}').isDirty()) {
            return true;
        }
    {% endif %}
    return {{ webix_wizard.prefix }}wizard_changed;
}

/**
 * Finish from a step without changes to send: saving at the end the server writes the kept steps, saving at every step
 * it runs post_finish_valid on the steps already saved. load_js covers the page with its overlay until the answer, so a second click does not send Finish again. Only an
 * answer received replaces the state of the address bar, never adds one: the step that stops Finish, or the page where
 * the wizard ends. A refused request (403, 500) leaves the state as it is.
 */
function {{ webix_wizard.prefix }}wizard_send_finish() {
    // the step page of the answer sets it again: the list Finish goes to leaves it null
    {{ webix_wizard.prefix }}wizard_url_step = null;
    var data = {{ webix_wizard.prefix }}wizard_skip_data();
    data["_finish"] = "true";
    data["_version"] = "{{ webix_wizard.version }}";
    load_js("{{ webix_wizard.url_step|escapejs }}", undefined, undefined, "POST", data, undefined, undefined, abortAllPending=true, undefined, undefined, function (data, textStatus) {
        if (textStatus != "success") {
            {{ webix_wizard.prefix }}wizard_url_step = "{{ webix_wizard.url_step|escapejs }}";
            return;
        }
        // an answer that is not a step is the page where the wizard ends
        if ({{ webix_wizard.prefix }}wizard_url_step == null) {
            {{ webix_wizard.prefix }}wizard_url_step = "{{ webix_wizard.url_finish|escapejs }}";
        }
        {{ webix_wizard.prefix }}wizard_replace_state();
    }, undefined, false);
}

/**
 * Opens a step of the wizard, or ends it with step_id '_finish'. The step on screen goes to the server first when
 * the user changed it, or when it is not saved yet and the user moves forward: leaving a step never loses its
 * changes, and going back from an empty step does not ask to fill it. forward (Next) passes over the steps skipped
 * by the page.
 */
function {{ webix_wizard.prefix }}wizard_goto(step_id, forward) {
    var step_forward = forward === true;
    {% if webix_wizard.step.has_form and not webix_wizard.step.readonly %}
        // "Continue anyway" of the warnings clicks again the button below: the step and the direction chosen before still hold
        if (webix.storage.local.get("{{ form.webix_id }}_warnings_accepted") != null && {{ webix_wizard.prefix }}wizard_step_next != null) {
            step_id = {{ webix_wizard.prefix }}wizard_step_next;
            step_forward = {{ webix_wizard.prefix }}wizard_step_forward;
        }
    {% endif %}
    {{ webix_wizard.prefix }}wizard_step_forward = step_forward;
    if (step_id == '{{ webix_wizard.step.id }}') {
        return;
    }
    {% if webix_wizard.step.has_form and not webix_wizard.step.readonly %}
        var previous_steps = [{% for previous_id in webix_wizard.previous_ids %}'{{ previous_id }}', {% endfor %}];
        // a step whose form is not drawn (objects that block it) has nothing to send: it is only navigated
        var can_save = $$('{{ form.webix_id }}') != undefined && typeof {{ webix_wizard.prefix }}wizard_save === "function";
        if (can_save && ({{ webix_wizard.prefix }}wizard_is_changed() || ({% if webix_wizard.step.done or webix_wizard.step.skipped %}false{% else %}true{% endif %} && previous_steps.indexOf(step_id) == -1))) {
            {{ webix_wizard.prefix }}wizard_step_next = step_id;
            webix.storage.local.put("last_button_click", '{{ webix_wizard.prefix }}{% if webix_wizard.next_step or webix_wizard.save_each_step %}wizard_next{% else %}wizard_finish_button{% endif %}');
            {{ webix_wizard.prefix }}wizard_save();
            return;
        }
    {% endif %}
    {% if not webix_wizard.save_each_step or webix_wizard.has_post_permission %}
        if (step_id == '_finish') {
            {{ webix_wizard.prefix }}wizard_send_finish();
            return;
        }
    {% endif %}
    // a user who cannot save leaves the wizard: Finish would be refused
    if (step_id == '_finish') {
        load_js("{{ webix_wizard.url_finish|escapejs }}", undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending=true);
        return;
    }
    // the skips asked by a page with nothing else to send
    if (Object.keys({{ webix_wizard.prefix }}wizard_skips).length > 0) {
        {{ webix_wizard.prefix }}wizard_send_skips(step_id);
        return;
    }
    load_js("{{ webix_wizard.url_step|escapejs }}".replace("_step={{ webix_wizard.step.id }}", "_step=" + step_id), undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending=true);
}
