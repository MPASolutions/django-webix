{% extends "django_webix/generic/list.js" %}

{% block extrajs_post %}
{{ block.super }}

function command_execute(id) {
    if (id == null) {
        webix.alert({
            title: "{{_("Error")|escapejs}}",
            type: "alert-warning"
        });
    } else {
        $.ajax({
                {# split/join instead of replaceAll: ES2021, missing on Safari < 13.1 (iOS 12) #}
                url: '{% url "dwcommands_manager.commandexecution.execute" pk=0 %}'.split('0').join(id),
                method: 'POST',
                success: function (risposta) {
                    webix.message({type: "success", text: "{{_("Started")|escapejs}}"});
                },
                error: function (xhr, textStatus) {
                    webix_ajax_error_alert(xhr, textStatus);
                }
            }
        );
    }
}
{% endblock %}
