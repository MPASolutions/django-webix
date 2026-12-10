{% load static i18n django_webix_utils %}
{% blocktrans with username=user|escape_webix asvar title %}Password change for {{ username }}{% endblocktrans %}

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

$$("{{ webix_container_id }}").addView({
    cols:[
        {},
        {
            rows: [
                {
                    height: 30,
                },
                {% block extra_pre_form %}
                {% endblock %}
                {
                    id: "password_change_form",
                    view: "form",
                    type: "form",
                    scroll: false,
                    width: 400,
                    elements: [
                        {
                            labelWidth: 130,
                            view: "text",
                            id: "id_old_password",
                            name: "old_password",
                            type: "password",
                            label: "{{ _("Current password")|escapejs }}",
                            required: true
                        },
                        {
                            labelWidth: 130,
                            view: "text",
                            name: "new_password1",
                            id: "id_new_password1",
                            type: "password",
                            label: "{{ _("New password")|escapejs }}",
                            required: true
                        },
                        {
                            labelWidth: 130,
                            view: "text",
                            name: "new_password2",
                            id: "id_new_password2",
                            type: "password",
                            label: "{{ _("Password confirm")|escapejs }}",
                            required: true
                        },
                        {
                            margin: 5,
                            cols: [
                                {
                                    view: "button",
                                    id: 'id_button_change_password',
                                    label: "{{ _("Confirm")|escapejs }}",
                                    click: function () {
                                        if ($$('password_change_form').validate()) {
                                            $$('{{ webix_container_id }}').showOverlay("<img src='{% static 'django_webix/loading.gif' %}'>");
                                            $.ajax({
                                                {% with pattern_password_change=urls_namespace|add:':password_change' %}
                                                url: "{% url pattern_password_change %}",
                                                {% endwith %}
                                                dataType: "script",
                                                type: "POST",
                                                data: $$('password_change_form').getValues(),
                                                success: function (data, textStatus, jqXHR) {
                                                    $$('{{ webix_container_id }}').hideOverlay();
                                                },
                                                error: function (jqXHR, textStatus, errorThrown) {
                                                }
                                            });
                                            //webix.send("{% url 'dwadmin:password_change' %}", $$('password_change_form').getValues());
                                        }
                                    }
                                }
                            ]
                        }
                    ]
                },
                {# the layout fills the page under the form: the part left to the container is a white band #}
                {}
            ]
        },
        {}
    ]
});

$$('password_change_form').setValues({csrfmiddlewaretoken: "{{ csrf_token }}"});

{# Errors #}
{% include "django_webix/include/form_errors_server.js" %}
{% if is_errors_on_popup %}
    {% include "django_webix/include/form_errors_popup.js" %}
{% else %}
    {% include "django_webix/include/form_errors_message.js" %}
{% endif %}
