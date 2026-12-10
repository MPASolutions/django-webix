{% load django_webix_utils i18n %}

{% block webix_content %}

    {% block context_cleaner %}
        webix.ui([], $$("{{ webix_container_id }}"));
    {% endblock %}

    {% block toolbar_navigation %}
        {% include "django_webix/include/toolbar_navigation.js" %}{% include "django_webix/include/wizard_steps.js" %}
    {% endblock %}

    {% block content %}
        {% if content_template_name %}
            {% include content_template_name %}
        {% endif %}
    {% endblock %}

    {# The buttons stay at the bottom as on the steps with a form: a content shorter than the page leaves the space here #}
    $$("{{ webix_container_id }}").addView({gravity: 0.0001});

    {% block toolbar_wizard %}
        $$("{{ webix_container_id }}").addView({
            id: 'main_toolbar_form',
            view: "toolbar",
            margin: 5,
            height: 32,
            cols: [
                {# the same buttons and places of the steps with a form: on the last step Next is Finish #}
                {$template: "Spacer"},
                {% include "django_webix/include/wizard_buttons.js" with next_finishes=True %}
            ]
        });
    {% endblock %}

    {% block extrajs_post %}{% endblock %}

{% endblock %}
