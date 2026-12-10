{% load i18n django_webix_utils %}

webix.ui([], $$("{{ webix_container_id }}"));

$$("{{ webix_container_id }}").addView({
    view: "toolbar",
    cols: [
        {view: "label", label: '<span class="webix_icon fas fa-inbox"></span> {{ _("Outbox")|escapejs }}'},
        {
            view: "button",
            type: "icon",
            icon: "fas fa-sync",
            label: "{{ _("Reload")|escapejs }}",
            width: 110,
            click: function () {
                load_js("{% url "library.outbox" %}");
            }
        }
    ]
});

{% if mails %}
$$("{{ webix_container_id }}").addView({
    height: 560,
    cols: [
        {
            id: "outbox_list",
            view: "list",
            width: 380,
            select: true,
            type: {height: 64},
            template: function (obj) {
                return '<div style="font-weight:bold;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + webix.template.escape(obj.subject) + '</div>' +
                    '<div style="opacity:.7;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + webix.template.escape(obj.to) + '</div>';
            },
            data: [
                {% for mail in mails %}
                {
                    id: {{ forloop.counter }},
                    subject: "{{ mail.subject|escapejs }}",
                    to: "{{ mail.to|join:", "|escapejs }}",
                    from_email: "{{ mail.from_email|escapejs }}",
                    body: "{{ mail.body|escapejs }}",
                    attachments: {{ mail.attachments|length }}
                },
                {% endfor %}
            ],
            on: {
                onAfterSelect: function (id) {
                    $$("outbox_mail").setValues(this.getItem(id));
                }
            }
        },
        {view: "resizer"},
        {
            id: "outbox_mail",
            view: "template",
            scroll: "y",
            template: function (obj) {
                if (obj.subject === undefined) {
                    return "";
                }
                return '<div style="font-size:17px;font-weight:bold;margin-bottom:8px;">' + webix.template.escape(obj.subject) + '</div>' +
                    '<table style="color:#475466;margin-bottom:12px;">' +
                    '<tr><td style="width:70px;color:#7a8b99;">{{ _("From")|escapejs }}</td><td>' + webix.template.escape(obj.from_email) + '</td></tr>' +
                    '<tr><td style="color:#7a8b99;">{{ _("To")|escapejs }}</td><td>' + webix.template.escape(obj.to) + '</td></tr>' +
                    (obj.attachments ? '<tr><td style="color:#7a8b99;">{{ _("Files")|escapejs }}</td><td>' + obj.attachments + '</td></tr>' : '') +
                    '</table>' +
                    '<pre style="white-space:pre-wrap;font-family:inherit;font-size:14px;line-height:1.5;border-top:1px solid #e3e8ee;padding-top:12px;">' + webix.template.escape(obj.body) + '</pre>';
            }
        }
    ]
});
$$("outbox_list").select($$("outbox_list").getFirstId());
{% else %}
$$("{{ webix_container_id }}").addView({
    view: "template",
    height: 160,
    css: {"text-align": "center"},
    template: '<div style="padding-top:40px;color:#7a8b99;"><span class="webix_icon fas fa-inbox" style="font-size:32px;"></span>' +
        '<div style="margin-top:8px;">{{ _("No mail sent since the server started. Send a message from Sender or ask for a password reset.")|escapejs }}</div></div>'
});
{% endif %}
