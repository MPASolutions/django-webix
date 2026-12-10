{% load django_webix_utils i18n %}

$$("{{ webix_container_id }}").addView({
    view: "scrollview",
    scroll: "y",
    body: {
        {# the margins of a form: its labels start 2px inside it, a template pads its text 5px #}
        padding: {top: 12, bottom: 12, left: 9, right: 12},
        rows: [
            {% for section in summary %}
                {
                    cols: [
                        {view: "template", type: "section", template: '{{ section.name|escape_webix|escapejs }}'},
                        {
                            view: "tootipButton",
                            type: "base",
                            label: '{{ _("Edit")|escapejs }}',
                            width: 120,
                            click: function () {
                                {{ webix_wizard.prefix }}wizard_goto('{{ section.id }}');
                            }
                        }
                    ]
                },
                {% if section.skipped %}
                    {view: "template", borderless: true, autoheight: true, template: '{{ _("Step skipped")|escapejs }}'},
                {% endif %}
                {% for row in section.rows %}
                    {
                        cols: [
                            {view: "template", borderless: true, autoheight: true, width: 250, template: '{{ row.label|escape_webix|escapejs }}'},
                            {view: "template", borderless: true, autoheight: true, template: '{{ row.value|escape_webix|escapejs }}'}
                        ]
                    },
                {% endfor %}
                {% for table in section.tables %}
                    {
                        cols: [
                            {view: "template", borderless: true, autoheight: true, width: 250, template: '{{ table.name|escape_webix|escapejs }}'},
                            {% include "django_webix/include/wizard_summary_table.js" %}
                        ]
                    },
                    {# the rows of the nested inlines under the table, by row of the inline, indented #}
                    {% for row in table.rows %}
                        {% for nested_table in row.tables %}
                            {% if nested_table.rows %}
                                {
                                    cols: [
                                        {view: "template", borderless: true, autoheight: true, width: 250, template: '{{ nested_table.name|escape_webix|escapejs }} ({{ row.label|escape_webix|escapejs }})'},
                                        {width: 24},
                                        {% include "django_webix/include/wizard_summary_table.js" with table=nested_table %}
                                    ]
                                },
                            {% endif %}
                        {% endfor %}
                    {% endfor %}
                {% endfor %}
            {% endfor %}
        ]
    }
});
