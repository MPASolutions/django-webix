{% extends "django_webix/generic/form.js" %}
{% load i18n django_webix_utils %}

{% block form_standard %}
{# what the file holds, with the two sample files to download #}
$$("{{ webix_container_id }}").addView({
    view: "template",
    autoheight: true,
    borderless: true,
    template: '<div style="line-height:1.6;">' +
        '<div style="font-size:16px;font-weight:bold;">{{ _("Import books from Excel or CSV")|escapejs }}</div>' +
        '<div>{{ _("One book per row, with the columns title, author, isbn, published, pages and price. The author must already be in the library.")|escapejs }}</div>' +
        '<div style="margin-top:6px;">' +
        '<a href="{% url "library.book.import_sample" %}" download style="color:#1ca1c1;text-decoration:none;"><span class="webix_icon fas fa-file-excel" style="color:#27ae60;"></span>{{ _("Sample file")|escapejs }}</a>' +
        '<span style="margin:0 12px;color:#ccc;">|</span>' +
        '<a href="{% url "library.book.import_sample" %}?errors=1" download style="color:#1ca1c1;text-decoration:none;"><span class="webix_icon fas fa-file-excel" style="color:#c0392b;"></span>{{ _("Sample file with an error on every row")|escapejs }}</a>' +
        '</div></div>'
});
{{ block.super }}
{% endblock %}

{% block toolbar_form %}
$$("{{ webix_container_id }}").addView({
    id: 'main_toolbar_form',
    view: "toolbar",
    margin: 5,
    cols: [
        {},
        {
            id: '{{ form.webix_id }}_send',
            view: "tootipButton",
            type: "form",
            align: "right",
            label: '<span class="webix_icon fas fa-file-import"></span> {{ _("Read the file")|escapejs }}',
            width: 160,
            click: function () {
                webix.storage.local.put("last_button_click", '{{ form.webix_id }}_send');
                {% include "django_webix/include/toolbar_form_save.js" %}
            }
        }
    ]
});
{% endblock %}

{% block extrajs_post %}
{# the form takes the height of its line, the result goes right under the button #}
$$("id_mode").getFormView().define("height", 100);
$$("id_mode").getFormView().resize();
{% if importer.valid %}
{# a valid file: the books read, saved or only checked #}
$$("{{ webix_container_id }}").addView({
    rows: [
        {
            view: "template",
            autoheight: true,
            borderless: true,
            css: {"background": "#eaf7ef", "border-left": "4px solid #27ae60"},
            template: '<div style="padding:4px 0;"><span class="webix_icon fas fa-check-circle" style="color:#27ae60;"></span>' +
                '<b>{{ importer.meta.filename|escape_webix|escapejs }}</b>: ' +
                '{% if saved %}{% blocktrans count counter=books|length %}{{ counter }} book imported.{% plural %}{{ counter }} books imported.{% endblocktrans %}{% else %}{% blocktrans count counter=books|length %}{{ counter }} valid row, nothing saved: choose Check and import to add it.{% plural %}{{ counter }} valid rows, nothing saved: choose Check and import to add them.{% endblocktrans %}{% endif %}</div>'
        },
        {
            view: "datatable",
            autoheight: true,
            scroll: false,
            columns: escape_datatable_columns([
                {id: "title", header: "{{ _("Title")|escapejs }}", fillspace: true},
                {id: "author", header: "{{ _("Author")|escapejs }}", width: 180},
                {id: "isbn", header: "{{ _("ISBN")|escapejs }}", width: 140},
                {id: "published", header: "{{ _("Published")|escapejs }}", width: 110},
                {id: "pages", header: "{{ _("Pages")|escapejs }}", width: 80, css: {"text-align": "right"}},
                {id: "price", header: "{{ _("Price")|escapejs }}", width: 90, css: {"text-align": "right"}}
            ]),
            data: [
                {% for book in books %}
                {
                    title: "{{ book.title|escapejs }}",
                    author: "{{ book.author|escapejs }}",
                    isbn: "{{ book.isbn|escapejs }}",
                    published: "{{ book.published|date:"SHORT_DATE_FORMAT"|escapejs }}",
                    pages: "{{ book.pages|default_if_none:"" }}",
                    price: "{% if book.price is not None %}{{ book.price|floatformat:2 }}{% endif %}"
                },
                {% endfor %}
            ]
        }
    ]
});
{% endif %}
{# the errors of the file in the window of the package #}
{% include "django_webix/validator/form_import_validation.js" %}
{% endblock %}
