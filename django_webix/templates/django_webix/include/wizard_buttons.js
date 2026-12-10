{% load django_webix_utils i18n %}

{% if webix_wizard.previous_step %}
    {
        id: '{{ webix_wizard.prefix }}wizard_back',
        view: "tootipButton",
        type: "base",
        align: "right",
        label: '{{ _("Back")|escapejs }}',
        width: 120,
        click: function () {
            {{ webix_wizard.prefix }}wizard_goto('{{ webix_wizard.previous_step }}');
        }
    },
{% endif %}
{% if webix_wizard.step.skip_button and webix_wizard.has_post_permission %}
    {# Skip moves on without sending the step: the step is not asked any more until the user fills it #}
    {
        id: '{{ webix_wizard.prefix }}wizard_skip',
        view: "tootipButton",
        type: "base",
        align: "right",
        label: '{{ webix_wizard.step.label_skip|escape_webix|escapejs }}',
        width: 120,
        click: function () {
            {{ webix_wizard.prefix }}wizard_skips['{{ webix_wizard.step.id }}'] = true;
            {{ webix_wizard.prefix }}wizard_step_forward = true;
            {% if webix_wizard.next_step %}
                {{ webix_wizard.prefix }}wizard_send_skips('{{ webix_wizard.next_step }}');
            {% else %}
                {{ webix_wizard.prefix }}wizard_send_finish();
            {% endif %}
        }
    },
{% endif %}
{% if webix_wizard.next_step or next_finishes %}
    {
        id: '{{ webix_wizard.prefix }}wizard_next',
        view: "tootipButton",
        type: "form",
        css: "webix_primary",
        align: "right",
        {% if webix_wizard.next_step %}
            label: '{% firstof webix_wizard.step.label_next _("Next") as label_next %}{{ label_next|escape_webix|escapejs }}',
        {% else %}
            label: '{{ webix_wizard.label_finish|escape_webix|escapejs }}',
        {% endif %}
        width: {% if webix_wizard.step.label_next or not webix_wizard.next_step %}300{% else %}120{% endif %},
        {% if not webix_wizard.next_step and not webix_wizard.has_finish_permission %}
            {% if webix_wizard.remove_disabled_buttons %} hidden: true, {% endif %}
            disabled: true,
            tooltip: "{% for i in webix_wizard.info_no_post_permission %}{{ i|escape_webix|escapejs }}{% if not forloop.last %}, {% endif %}{% endfor %}",
        {% endif %}
        click: function () {
            {{ webix_wizard.prefix }}wizard_goto('{% if webix_wizard.next_step %}{{ webix_wizard.next_step }}{% else %}_finish{% endif %}', true);
        }
    },
{% endif %}
