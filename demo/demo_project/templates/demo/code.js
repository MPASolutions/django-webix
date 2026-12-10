{% load i18n django_webix_utils %}

{# one window at a time: a second click on Code replaces the first #}
if ($$('demo_code_window') !== undefined) {
    $$('demo_code_window').destructor();
}

{# the plain text of each file, for the copy button #}
var demo_code_sources = {
    {% for file in files %}
    "demo_code_{{ forloop.counter }}": "{{ file.text|escapejs }}",
    {% endfor %}
};
var demo_code_paths = {
    {% for file in files %}
    "demo_code_{{ forloop.counter }}": "{{ file.path|escape_webix|escapejs }}",
    {% endfor %}
};

/**
 * Copies the text of the file shown in the window and tells the user
 */
function demo_code_copy() {
    var text = demo_code_sources[$$('demo_code_tabs').getValue()];
    var done = function () {
        webix.message({type: "success", text: "{{ _("Copied to the clipboard")|escapejs }}", expire: 2000});
    };
    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(done);
        return;
    }
    {# without a secure context (an address other than localhost) the old way: a hidden textarea #}
    var area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    document.body.removeChild(area);
    done();
}

webix.ui({
    view: "window",
    id: "demo_code_window",
    modal: true,
    position: "center",
    width: Math.min(1000, window.innerWidth - 40),
    height: Math.min(640, window.innerHeight - 40),
    move: true,
    resize: true,
    head: {
        view: "toolbar",
        padding: {left: 12, right: 4},
        cols: [
            {id: "demo_code_title", view: "label", label: "{{ files.0.path|escape_webix|escapejs }}"},
            {
                view: "button",
                label: '<span class="webix_icon fas fa-copy"></span> {{ _("Copy")|escapejs }}',
                width: 100,
                click: demo_code_copy
            },
            {
                view: "icon",
                icon: "fas fa-times",
                tooltip: "{{ _("Close")|escapejs }}",
                click: function () {
                    $$('demo_code_window').destructor();
                }
            }
        ]
    },
    body: {
        rows: [
            {
                view: "tabbar",
                id: "demo_code_tabs",
                multiview: true,
                {% if files|length == 1 %}hidden: true,{% endif %}
                options: [
                    {% for file in files %}
                    {id: "demo_code_{{ forloop.counter }}", value: "{{ file.name|escape_webix|escapejs }}"},
                    {% endfor %}
                ],
                on: {
                    onChange: function (id) {
                        $$('demo_code_title').setValue(demo_code_paths[id]);
                    }
                }
            },
            {
                cells: [
                    {% for file in files %}
                    {
                        id: "demo_code_{{ forloop.counter }}",
                        view: "template",
                        css: "demo_code",
                        scroll: "auto",
                        template: "<pre>{{ file.text|escape_webix|escapejs }}</pre>"
                    },
                    {% endfor %}
                ]
            }
        ]
    }
}).show();
