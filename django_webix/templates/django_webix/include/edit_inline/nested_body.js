{% load django_webix_utils %}{% comment %}
The nested inlines in the body of a stacked row, after its fields: a container for each one, filled by nested.js,
or the button that opens their window.
{% endcomment %}{% if inline.nested_position == "window" %}, {cols: [{{ row.as_webix_nested_button|safe }}, {}]}{% else %}{% for nested_inline in row.nested %}, {view: "template", template: "{{ nested_inline.get_name|escape_webix|escapejs }}", type: "section"}, {id: '{{ nested_inline.get_container_id }}', rows: []}{% endfor %}{% endif %}
