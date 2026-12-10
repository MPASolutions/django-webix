{% extends "django_webix/generic/detail.js" %}
{% load i18n django_webix_utils %}

{% block content %}
webix.ui([], $$("{{ webix_container_id }}"));

{% include "django_webix/include/toolbar_navigation.js" %}

$$("{{ webix_container_id }}").addView({
    type: "space",
    cols: [
        {
            view: "template",
            width: 220,
            borderless: true,
            template: '{% if object.cover %}<img src="{{ object.cover.url|escapejs }}" style="width:100%;border-radius:4px;" alt="">{% else %}<div style="height:280px;border-radius:4px;background:#e8eef4;display:flex;align-items:center;justify-content:center;color:#7a8b99;"><span class="webix_icon fas fa-book" style="font-size:48px;"></span></div>{% endif %}'
        },
        {
            rows: [
                {
                    view: "template",
                    autoheight: true,
                    template: '<div style="font-size:20px;font-weight:bold;margin-bottom:4px;">{{ object.title|escape_webix|escapejs }}</div>' +
                        '<div style="font-size:15px;color:#5a6b79;margin-bottom:12px;">{{ object.author|escape_webix|escapejs }}</div>' +
                        '<table style="border-spacing:0 6px;">' +
                        '<tr><td style="width:120px;color:#7a8b99;">{{ _("Genres")|escapejs }}</td><td>{% for genre in object.genres.all %}{{ genre|escape_webix|escapejs }}{% if not forloop.last %}, {% endif %}{% empty %}-{% endfor %}</td></tr>' +
                        '<tr><td style="color:#7a8b99;">{{ _("ISBN")|escapejs }}</td><td>{{ object.isbn|escape_webix|escapejs }}</td></tr>' +
                        '<tr><td style="color:#7a8b99;">{{ _("Published")|escapejs }}</td><td>{{ object.published|date:"DATE_FORMAT"|default:"-"|escapejs }}</td></tr>' +
                        '<tr><td style="color:#7a8b99;">{{ _("Pages")|escapejs }}</td><td>{{ object.pages|default:"-" }}</td></tr>' +
                        '<tr><td style="color:#7a8b99;">{{ _("Price")|escapejs }}</td><td>{% if object.price is not None %}{{ object.price|floatformat:2 }}{% else %}-{% endif %}</td></tr>' +
                        '<tr><td style="color:#7a8b99;">{{ _("Rating")|escapejs }}</td><td>{% if rating.count %}{{ rating.average|floatformat:1 }} / 5 ({% blocktrans count counter=rating.count %}{{ counter }} review{% plural %}{{ counter }} reviews{% endblocktrans %}){% else %}-{% endif %}</td></tr>' +
                        '</table>' +
                        '<p style="line-height:1.5;">{{ object.description|escape_webix|escapejs }}</p>'
                },
                {
                    view: "datatable",
                    autoheight: true,
                    scroll: false,
                    columns: escape_datatable_columns([
                        {id: "number", header: "{{ _("Chapter")|escapejs }}", width: 90, css: {"text-align": "right"}},
                        {id: "title", header: "{{ _("Title")|escapejs }}", fillspace: true}
                    ]),
                    data: [
                        {% for chapter in object.chapters.all %}
                        {id: {{ chapter.pk }}, number: {{ chapter.number }}, title: "{{ chapter.title|escapejs }}"},
                        {% endfor %}
                    ]
                }
            ]
        }
    ]
});
{% endblock %}
