{% extends "django_webix/include/toolbar_form.js" %}
{% load django_webix_utils i18n %}

{% block button_delete %}
    {# Delete removes the root, so it is only on the first step with a form on the root #}
    {% if webix_wizard.step.is_delete %}{{ block.super }}{% endif %}
{% endblock %}

{% block extra_buttons_right %}
    {# Back and Next on the right, before Save. Saving at every step, Next of the last step is Finish; saving at the end, Finish takes the place of Save #}
    {% include "django_webix/include/wizard_buttons.js" with next_finishes=webix_wizard.save_each_step %}
{% endblock %}

{# The functions of the form come from wizard_form.js, after this toolbar: a step template can replace it #}
{% block form_validate %}{% endblock %}

{% block button_save %}
    {% if webix_wizard.save_each_step %}
        {# Save stops the wizard halfway and goes to the list, sent by the save of the wizard: the address bar follows the answer, an error frees the page. #}
        {# Next already saves and moves on, so there is no Save and continue; on the last step Finish saves and leaves, so there is no Save #}
        {% if is_enable_button_save_gotolist and webix_wizard.url_gotolist and webix_wizard.next_step %}
            {
                id: '{{ form.webix_id }}_save',
                view: "tootipButton",
                type: "form",
                css: "webix_secondary",
                align: "right",
                label: '{% if request.user_agent.is_mobile %}<div title="{{ webix_wizard.label_save|escape_webix|escapejs }}"><i style="cursor:pointer" class="webix_icon far fa-file-download"></i><i style="cursor:pointer" class="webix_icon far fa-list"></i></div>{% else %}{{ webix_wizard.label_save|escape_webix|escapejs }}{% endif %}',
                width: {% if request.user_agent.is_mobile %}60{% else %}120{% endif %},
                {% if webix_wizard.step.readonly %}
                    {% if webix_wizard.remove_disabled_buttons %} hidden: true, {% endif %}
                    disabled: true,
                    tooltip: "{% for i in webix_wizard.info_no_save_permission %}{{ i|escape_webix|escapejs }}{% if not forloop.last %}, {% endif %}{% endfor %}",
                {% endif %}
                click: function () {
                    webix.storage.local.put("last_button_click", '{{ form.webix_id }}_save');
                    {{ webix_wizard.prefix }}wizard_step_next = null;
                    {{ webix_wizard.prefix }}wizard_save_gotolist();
                }
            }
        {% endif %}
    {% elif not webix_wizard.next_step %}
        {
            id: '{{ webix_wizard.prefix }}wizard_finish_button',
            view: "tootipButton",
            type: "form",
            css: "webix_primary",
            align: "right",
            label: '{{ webix_wizard.label_finish|escape_webix|escapejs }}',
            width: 200,
            {% if not webix_wizard.has_finish_permission %}
                {% if webix_wizard.remove_disabled_buttons %} hidden: true, {% endif %}
                disabled: true,
                tooltip: "{% for i in webix_wizard.info_no_post_permission %}{{ i|escape_webix|escapejs }}{% if not forloop.last %}, {% endif %}{% endfor %}",
            {% endif %}
            click: function () {
                {{ webix_wizard.prefix }}wizard_goto('_finish');
            }
        }
    {% endif %}
{% endblock %}
