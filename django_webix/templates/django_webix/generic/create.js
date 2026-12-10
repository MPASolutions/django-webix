{% load django_webix_utils i18n %}

{% block webix_content %}

    {% block context_cleaner %}
        webix.ui([], $$("{{ webix_container_id }}"));
    {% endblock %}

    {% block toolbar_navigation %}
        {% if webix_wizard %}{% include "django_webix/include/toolbar_navigation.js" with model=webix_wizard.model object=webix_wizard.root layers=webix_wizard.layers pk_field_name=webix_wizard.pk_field_name %}{% include "django_webix/include/wizard_steps.js" %}{% else %}{% include "django_webix/include/toolbar_navigation.js" %}{% endif %}
    {% endblock %}

    {% if failure_add_blocking_objects %}
        {% block failure_blocking_objects %}
            {% include "django_webix/include/list_failure_blocking_objects.js" with failure_blocking_objects=failure_add_blocking_objects %}
        {% endblock %}
    {% else %}
        {% if failure_add_related_objects %}
            {% block failure_related_objects %}
                {% include "django_webix/include/list_failure_related_objects.js" with failure_related_objects=failure_add_related_objects %}
            {% endblock %}
        {% else %}
            {% block form_standard %}
                {% if template_style == 'standard' %}
                    {% include "django_webix/include/form_standard.js" %}
                {% endif %}
                {% if template_style == 'tabs' %}
                    {% include "django_webix/include/form_tabs.js" %}
                {% endif %}
                {% if template_style == 'monotabs' %}
                    {% include "django_webix/include/form_monotabs.js" %}
                {% endif %}
            {% endblock %}
        {% endif %}

        {% block toolbar_form %}
            {% if webix_wizard %}{% include "django_webix/include/toolbar_form_wizard.js" %}{% else %}{% include "django_webix/include/toolbar_form.js" %}{% endif %}
        {% endblock %}
        {% if webix_wizard %}{% include "django_webix/include/wizard_form.js" %}{% endif %}

        {% block extrajs_post %}{% endblock %}
    {% endif %}

{% endblock %}
