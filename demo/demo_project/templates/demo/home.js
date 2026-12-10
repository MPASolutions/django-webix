{% load i18n django_webix_utils %}
{% include "django_webix/include/locale.js" %}

webix.ui([], $$("{{ webix_container_id }}"));

$$("{{ webix_container_id }}").addView({
    view: "template",
    borderless: true,
    autoheight: true,
    css: "demo_home",
    template: '<div style="padding:24px 28px 8px 28px;">' +
        '<div style="font-size:28px;font-weight:bold;color:#333;">django-webix</div>' +
        '<div style="font-size:16px;color:#475466;margin-top:8px;line-height:1.5;max-width:900px;">' +
        '{{ _("Django class-based views, forms, inlines and an admin, drawn in the browser by the Webix UI library. Every page of this demo is a working example on a small library: open it from the menu and press Code to read the source behind it.")|escape_webix|escapejs }}' +
        '</div></div>' +
        '<div style="display:flex;flex-wrap:wrap;gap:16px;padding:16px 28px 28px 28px;">' +
        {% for group in demo_menu %}
        '<div style="flex:1 1 280px;max-width:420px;background:#fff;border:1px solid #dadee0;border-radius:6px;padding:18px 20px;">' +
        '<div style="display:flex;align-items:center;gap:12px;">' +
        '<span class="webix_icon {{ group.section.icon }}" style="font-size:22px;color:#1ca1c1;width:28px;"></span>' +
        '<span style="font-size:17px;font-weight:bold;color:#333;">{{ group.section.title|escape_webix|escapejs }}</span></div>' +
        '<div style="color:#5a6b79;margin:10px 0 12px 0;line-height:1.45;">{{ group.section.description|escape_webix|escapejs }}</div>' +
        {% for item in group.entries %}
        '<div class="demo_link" data-key="{{ item.entry.key|escape_webix|escapejs }}" style="cursor:pointer;padding:5px 0;color:#1ca1c1;">' +
        '<span class="webix_icon fas fa-angle-right" style="width:14px;"></span>{{ item.entry.title|escape_webix|escapejs }}' +
        '<div style="color:#7a8b99;font-size:12px;margin-left:18px;line-height:1.4;">{{ item.entry.description|escape_webix|escapejs }}</div></div>' +
        {% endfor %}
        '</div>' +
        {% endfor %}
        '</div>',
    onClick: {
        demo_link: function (event, id, node) {
            demo_open(node.getAttribute("data-key"));
        }
    }
});
