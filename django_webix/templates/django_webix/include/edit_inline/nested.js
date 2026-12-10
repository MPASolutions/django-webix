{% load django_webix_utils i18n %}
{% comment %}
The nested inlines of a row, drawn in the containers of the row or in a hidden window opened by the row. Those of the
empty row are only kept by dw_nested_window and dw_nested_block: create_inline draws them for every row added.
{% endcomment %}
{% if inline.nested_position == "window" %}
dw_nested_window('{{ form.webix_id }}', {
    id: '{{ row.row_nested_id }}',
    title: "{% for nested_inline in row.nested %}{{ nested_inline.get_name|escape_webix|escapejs }}{% if not forloop.last %}, {% endif %}{% endfor %}: {% if row.instance.pk %}{{ row.instance|escape_webix|escapejs }}{% else %}{{ _("New Item")|escapejs }}{% endif %}",
    rows: [
        {% for nested_inline in row.nested %}
        {% if row.nested|length > 1 %}{view: "template", template: "{{ nested_inline.get_name|escape_webix|escapejs }}", type: "section"},{% endif %}
        {id: '{{ nested_inline.get_container_id }}', rows: []},
        {% endfor %}
    ]
});
{% endif %}
{% for nested_inline in row.nested %}
{% with nested_parent_position=inline.nested_position inline=nested_inline %}
{% if inline.template_name %}
{% include inline.template_name %}
{% else %}
{% include "django_webix/include/edit_inline/stacked.js" %}
{% endif %}
{% endwith %}
{% endfor %}
