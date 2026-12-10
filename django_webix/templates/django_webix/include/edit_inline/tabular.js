{% load django_webix_utils i18n %}

{% block webix_content %}

{# A nested inline is drawn by dw_nested_block, which keeps the one of the empty row for the rows added #}
{% if inline.nested %}dw_nested_block('{{ form.webix_id }}', '{{ inline.get_container_id }}', {% else %}$$('{{ inline.get_container_id|default_if_none:inline.get_container_id }}').addView({% endif %}{
    rows: [
        {# an inline without rows takes its headings from the empty row: the rows added go under them #}
        {% if inline|length > 0 %}
        {{ inline.0.get_tabular_header|safe }},
        {% else %}
        {{ inline.empty_form.get_tabular_header|safe }},
        {% endif %}
        {% if inline.rows_per_page %}
        {# Every row is still built and still posted: this only decides how many are on screen together. #}
        {
            view: "toolbar",
            id: '{{ inline.prefix|safe }}-pager',
            css: "dw_inline_pager",
            height: 34,
            cols: [
                {% if inline.nested %}
                {# a nested inline is copied as JSON, which drops the functions #}
                {view: "button", type: "icon", icon: "fas fa-chevron-left", width: 34, click: "dw_inline_page_step('{{ inline.prefix|safe }}-form', {{ inline.rows_per_page }}, '{{ inline.prefix|safe }}-pager-label', -1)"},
                {view: "button", type: "icon", icon: "fas fa-chevron-right", width: 34, click: "dw_inline_page_step('{{ inline.prefix|safe }}-form', {{ inline.rows_per_page }}, '{{ inline.prefix|safe }}-pager-label', 1)"},
                {% else %}
                {
                    view: "button", type: "icon", icon: "fas fa-chevron-left", width: 34,
                    click: function () {
                        dw_inline_page_step('{{ inline.prefix|safe }}-form', {{ inline.rows_per_page }}, '{{ inline.prefix|safe }}-pager-label', -1);
                    }
                },
                {
                    view: "button", type: "icon", icon: "fas fa-chevron-right", width: 34,
                    click: function () {
                        dw_inline_page_step('{{ inline.prefix|safe }}-form', {{ inline.rows_per_page }}, '{{ inline.prefix|safe }}-pager-label', 1);
                    }
                },
                {% endif %}
                {view: "label", id: '{{ inline.prefix|safe }}-pager-label', label: ""},
                {}
            ]
        },
        {% endif %}
        {
            id: '{{ inline.prefix|safe }}-form',
            borderless: true,
            type: 'clean',
            {# the headings lay out the rows: fields that fit their options keep the width of their column #}
            dw_tabular: true,
            {% if inline.nested %}
            {# what the rows can do, read by dw_nested_rows and dw_nested_add: it travels with the copies of the block #}
            dw_rows: {sortable_field: '{{ inline.sortable_field|default_if_none:""|safe }}', step: 10, per_page: {{ inline.rows_per_page|default:0 }}, panel: {% if inline.panel_fields %}true{% else %}false{% endif %}},
            {% endif %}
            rows: [
                {{ inline.management_form.as_webix|safe }},
                {% for inline_form in inline %}
                {
                    id: '{{ inline_form.prefix|safe }}-inline',
                    borderless: true,
                    type: 'clean',
                    {% if inline.panel_fields %}
                    {# Under body and never under rows at this level: webix consumes a rows array #}
                    {# and leaves a boolean, so create_inline, which copies this config, would #}
                    {# duplicate an empty container. as_webix_row_and_panel builds the elements once. #}
                    {% with row_and_panel=inline_form.as_webix_row_and_panel %}
                    body: {
                        borderless: true,
                        type: 'clean',
                        rows: [
                            {
                                borderless: true,
                                type: 'clean',
                                id: '{{ inline_form.prefix|safe }}-inline-body',
                                cols: [{{ row_and_panel.row|safe }}]
                            },
                            {# The panel fields stay inside the form even while hidden, so they keep being posted. #}
                            {
                                borderless: true,
                                type: 'clean',
                                hidden: true,
                                id: '{{ inline_form.panel_row_id|safe }}',
                                cols: [{{ row_and_panel.panel|safe }}]
                            }
                        ]
                    }
                    {% endwith %}
                    {% else %}
                    body: {
                        borderless: true,
                        type: 'clean',
                        id: '{{ inline_form.prefix|safe }}-inline-body',
                        cols: [{{ inline_form.as_webix|safe }}]
                    }
                    {% endif %}
                },

                {% endfor %}
                {
                    //css: 'empty-form',
                    hidden: true,
                    id: '{{ inline.prefix|safe }}-empty_form',
                    borderless: true,
                    type: 'clean',
                    {% if inline.panel_fields %}
                    {% with row_and_panel=inline.empty_form.as_webix_row_and_panel %}
                    body: {
                        borderless: true,
                        type: 'clean',
                        rows: [
                            {
                                borderless: true,
                                type: 'clean',
                                id: '{{ inline.prefix|safe }}-empty_form-body',
                                cols: [{{ row_and_panel.row|safe }}]
                            },
                            {
                                borderless: true,
                                type: 'clean',
                                hidden: true,
                                id: '{{ inline.empty_form.panel_row_id|safe }}',
                                cols: [{{ row_and_panel.panel|safe }}]
                            }
                        ]
                    }
                    {% endwith %}
                    {% else %}
                    body: {
                        borderless: true,
                        type: 'clean',
                        id: '{{ inline.prefix|safe }}-empty_form-body',
                        cols: [{{ inline.empty_form.as_webix|safe }}]
                    }
                    {% endif %}
                }
            ]
        },
        {% if inline.has_add_permission %}
        {
            cols: [
                {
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
                            // TODO: does not work when there are no inlines (0 inlines). This event is never reached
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

                            {% if inline.sortable_field %}
                            {# A row born after the page was built has to be wired on its own, and takes the last position #}
                            dw_bind_row_drag('{{ inline.prefix }}-form', inline_id + '-inline', '{{ inline.sortable_field|safe }}', 10);
                            dw_renumber_rows('{{ inline.prefix }}-form', '{{ inline.sortable_field|safe }}', 10);
                            {% endif %}
                            {% if inline.rows_per_page %}
                            {# Otherwise the row just asked for is born on a page nobody is looking at #}
                            dw_show_last_page('{{ inline.prefix }}-form', {{ inline.rows_per_page }}, '{{ inline.prefix }}-pager-label');
                            {% endif %}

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

{# Rows that can be dragged, paged, or hide part of themselves behind a button #}
{% block inline_rows_behaviour %}
{% if inline.nested %}
{# the same for the nested inline of a row added: dw_nested_create calls it on the copy #}
dw_nested_rows('{{ inline.prefix|safe }}');
{% else %}
{% if inline.sortable_field %}
dw_make_sortable('{{ inline.prefix|safe }}-form', '{{ inline.sortable_field|safe }}', 10);
{% endif %}
{% if inline.panel_fields or inline.rows_per_page %}
{# Registered now, searched when a save is refused: while the page is being built #}
{# nothing has been validated yet, so there is no row to bring into view. #}
dw_register_inline_rows('{{ inline.prefix|safe }}-form', {{ inline.rows_per_page|default:0 }}, '{{ inline.prefix|safe }}-pager-label');
{% endif %}
{% if inline.rows_per_page %}
dw_paginate_inline('{{ inline.prefix|safe }}-form', {{ inline.rows_per_page }}, '{{ inline.prefix|safe }}-pager-label');
{% endif %}
{% endif %}
{% endblock %}
{% endif %}

{% if inline.nested_inlines %}
{% for inline_form in inline %}{% include "django_webix/include/edit_inline/nested.js" with row=inline_form %}{% endfor %}
{% include "django_webix/include/edit_inline/nested.js" with row=inline.empty_form %}
{% endif %}

{% endblock %}
