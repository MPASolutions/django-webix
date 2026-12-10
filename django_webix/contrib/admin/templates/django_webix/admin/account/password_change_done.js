{% load static i18n django_webix_utils %}
{% blocktrans with username=user|escape_webix asvar title %}Password of {{ username }} changed{% endblocktrans %}

webix.ui([], $$("{{ webix_container_id }}"));


$$("{{ webix_container_id }}").addView({
    id: 'main_toolbar_navigation',
    view: "toolbar",
    margin: 5,
    cols: [
        {
            view: "template",
            type: "header",
            borderless: true,
            template: '<div style="width:100%; text-align:center;"><strong>{{ title|escapejs }}</strong></div>'
        }
    ]
}, 0);
