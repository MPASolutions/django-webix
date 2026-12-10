{% load django_webix_utils %}{
    view: "datatable",
    autoheight: true,
    scroll: false,
    columns: [
        {% for column in table.columns %}
            {id: 'c{{ forloop.counter0 }}', header: '{{ column.label|escape_webix|escapejs }}', fillspace: true},
        {% endfor %}
    ],
    data: [
        {% for row in table.rows %}
            {
                {% for value in row.values %}
                    c{{ forloop.counter0 }}: '{{ value|escape_webix|escapejs }}',
                {% endfor %}
            },
        {% endfor %}
    ]
}
