{% load django_webix_utils i18n %}

{% block webix_content %}

{# A nested inline is drawn by dw_nested_block, which keeps the one of the empty row for the rows added #}
{% if inline.nested %}dw_nested_block('{{ form.webix_id }}', '{{ inline.get_container_id }}', {% else %}$$('{{ inline.get_container_id|default_if_none:inline.get_container_id }}').addView({% endif %}{
    rows: [
        {
            {% if inline.nested %}
            {# inside a panel or a window that scrolls already: a scrollview in it would have no height #}
            rows: [{
            {% else %}
            view: "scrollview", // needed for add item
            {# the scrollbar of webix.CustomScroll, on in the admin, takes no room: it would cover the trash column #}
            scroll: "native-y",
            body: {
            {% endif %}
                rows: [
                    {
                        id: '{{ inline.prefix }}-form',
                        view: "accordion",
                        multi: {% if inline.accordion_multi is False %}false{% else %}true{% endif %},
                        {% if inline.accordion_collapsed %}
                        collapsed:true,
                        {% endif %}
                        rows: [
                            {{ inline.management_form.as_webix|safe }},
                            {% for inline_form in inline %}
                            {
                                id: '{{ inline_form.prefix|safe }}-inline',
                                header: "{% if inline_form.instance.pk %}{{ inline_form.instance|escape_webix|escapejs }}{% else %}{{_("New Item")|escapejs}}{% endif %}{% if inline_form.nested %} &nbsp;<span class='webix_badge dw_nested_count' style='background-color:#888 !important; position: relative;'>{{ inline_form.nested_count_label|escapejs }}</span>{% endif %}",{% if inline.accordion_multi is False and not forloop.first %}
                                collapsed: true,{% endif %}{% if inline.nested and nested_parent_position != "window" %}
                                css: "dw_nested_stacked",{% endif %}{% if inline_form.nested %}
                                {{ inline_form.as_webix_nested_names|safe }},{% endif %}
                                body: {
                                    id: '{{ inline_form.prefix|safe }}-inline-body',
                                    rows: [{{ inline_form.as_webix|safe }}{% if inline_form.nested %}{% include "django_webix/include/edit_inline/nested_body.js" with row=inline_form %}{% endif %}]
                                }
                            },
                            {% endfor %}
                            {
                                //  css: 'empty-form',
                                hidden: true,
                                id: '{{ inline.prefix|safe }}-empty_form',
                                header: "{{_("New Item")|escapejs}}{% if inline.empty_form.nested %} &nbsp;<span class='webix_badge dw_nested_count' style='background-color:#888 !important; position: relative;'>{{ inline.empty_form.nested_count_label|escapejs }}</span>{% endif %}",{% if inline.accordion_multi is False %}
                                {# one open item at a time: an open hidden item would take the place of the open one #}
                                collapsed: true,{% endif %}{% if inline.nested and nested_parent_position != "window" %}
                                css: "dw_nested_stacked",{% endif %}{% if inline.empty_form.nested %}
                                {{ inline.empty_form.as_webix_nested_names|safe }},{% endif %}
                                body: {
                                    id: '{{ inline.prefix|safe }}-empty_form-body',
                                    rows: [{{ inline.empty_form.as_webix|safe }}{% if inline.empty_form.nested %}{% include "django_webix/include/edit_inline/nested_body.js" with row=inline.empty_form %}{% endif %}]
                                }
                            }
                        ]
                    },
                ]
            }{% if inline.nested %}]{% endif %}
        },
        {% if inline.has_add_permission %}
        {
            height: 30,
            cols: [
                {
                    height: 30,
                    id: "{{ inline.prefix }}-add",
                    view: "tootipButton",
                    type: "form",
                    align: "right",
                    {% if inline.nested or inline.nested_inlines %}
                    {# two levels of rows, two Add one above the other: each one says what it adds #}
                    label: '{{ inline.empty_form.row_add_label|escapejs }}',
                    autowidth: true,
                    minWidth: 150,
                    {% else %}
                    label: '{{_("Add")|escapejs}}',
                    width: 150,
                    {% endif %}
                    {% if inline.nested %}
                    {# a nested inline is copied as JSON, which drops the functions #}
                    click: "dw_nested_add('{{ inline.prefix }}')"
                    {% else %}
                    on: {
                        onBeforeRender: function () {
                            var totalForms = $$("id_{{ inline.prefix }}-TOTAL_FORMS");
                            var maxNumForms = $$("id_{{ inline.prefix }}-MAX_NUM_FORMS");

                            var showAddButton = maxNumForms.getValue() === '' || (maxNumForms.getValue() - totalForms.getValue()) > 0;

                            // TODO: check if it works with 0 inlines

                            if (showAddButton) {
                                this.show();
                            } else {
                                this.hide();
                            }
                        },
                        onItemClick: function () {
                            // Default form
                            var empty_form = $$("{{ inline.prefix }}-empty_form");

                            // Management form
                            var totalForms = $$("id_{{ inline.prefix }}-TOTAL_FORMS");
                            var maxNumForms = $$("id_{{ inline.prefix }}-MAX_NUM_FORMS");

                            // create new accordion item
                            create_inline(empty_form, parseInt(totalForms.getValue()), '{{ inline.prefix }}-form');

                            // Add delete button event
                            var inline_id = '{{ inline.prefix }}-' + parseInt(totalForms.getValue());
                            delete_trigger(inline_id);

                            // Increment management form values
                            totalForms.setValue(parseInt(totalForms.getValue()) + 1);

                            // Check if user can add another inline
                            var showAddButton = maxNumForms.getValue() === '' || (maxNumForms.getValue() - totalForms.getValue()) > 0;
                            if (showAddButton) {
                                this.show();
                            } else {
                                this.hide();
                            }

                            {% block extra_trigger %}
                            if (typeof trigger_{{inline.prefix}} === "function") {
                                trigger_{{inline.prefix}}(inline_id);
                            }
                            {% endblock %}

                        }
                    }
                    {% endif %}
                },
                {}
            ]
        }
        {% endif %}
    ]
});

{# The nested inline of the empty row is only kept: its rows are wired when a row is added #}
{% if "__prefix__" not in inline.prefix %}
{# Delete trigger on all inlines #}
{% block trigger %}
{% for row in inline %}
delete_trigger("{{ row.prefix }}");
{% block extra_trigger_init %}
{# the prefix of a nested inline is not the name of a function #}
{% if not inline.nested %}
if (typeof trigger_{{inline.prefix}} === "function") {
    trigger_{{inline.prefix}}("{{ row.prefix }}");
}
{% endif %}
{% endblock %}
{% endfor %}
{% endblock %}


{# Rules event on all inlines #}
{% block rules %}
{% for row in inline %}
{% for field in row %}
add_rule("{{ field.auto_id }}");
{% endfor %}
{% endfor %}
{% endblock %}
{% endif %}

{% if inline.nested_inlines %}
{% for inline_form in inline %}{% include "django_webix/include/edit_inline/nested.js" with row=inline_form %}{% endfor %}
{% include "django_webix/include/edit_inline/nested.js" with row=inline.empty_form %}
{% endif %}

{% endblock %}
