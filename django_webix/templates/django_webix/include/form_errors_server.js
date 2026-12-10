{% load django_webix_utils %}
var errors = [];
{% block webix_form_errors %}
    {% for error in form.non_field_errors %}
        errors.push({"label":null, "error":"{{ error|escape_webix|escapejs }}"});
    {% endfor %}
    {% for field in form %}
        {% for error in field.errors %}
            errors.push({"label":"{{ field.label|safe|escapejs }}", "error":"{{ error|escape_webix|escapejs }}", "name":"{{ field.html_name }}"});
        {% endfor %}
    {% endfor %}
{% endblock %}
{% block webix_inline_errors %}
    {% for inline in inlines %}
        {# formset level errors raised by BaseInlineFormSet.clean(): they belong to no single form #}
        {% for error in inline.non_form_errors %}
            errors.push({"label":null, "error":"{{ error|escape_webix|escapejs }}"});
        {% endfor %}
        {% for inline_form in inline %}
            {% with form=inline_form %}
                 {% for error in form.non_field_errors %}
                     errors.push({"label":null, "error":"{{ error|escape_webix|escapejs }}"});
                {% endfor %}
                {% for field in form %}
                    {% for error in field.errors %}
                        errors.push({"label":"{{ field.label|safe|escapejs }}", "error":"{{ error|escape_webix|escapejs }}", "name":"{{ field.html_name }}"});
                    {% endfor %}
               {% endfor %}
                {# errors of the inlines nested in the row #}
                {% for nested_inline in form.nested %}
                    {% for error in nested_inline.non_form_errors %}
                        errors.push({"label":null, "error":"{{ error|escape_webix|escapejs }}"});
                    {% endfor %}
                    {% for nested_form in nested_inline %}
                        {% for error in nested_form.non_field_errors %}
                            errors.push({"label":null, "error":"{{ error|escape_webix|escapejs }}"});
                        {% endfor %}
                        {% for field in nested_form %}
                            {% for error in field.errors %}
                                errors.push({"label":"{{ field.label|safe|escapejs }}", "error":"{{ error|escape_webix|escapejs }}", "name":"{{ field.html_name }}"});
                            {% endfor %}
                        {% endfor %}
                    {% endfor %}
                {% endfor %}
            {% endwith %}
        {% endfor %}
    {% endfor %}
{% endblock %}
