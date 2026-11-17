{# Checkbox, button, and display templates for Webix lists #}
{% load static i18n %}

function custom_checkbox(obj, common, value) {
    if ((value == 'False') || (value == 'false') || (value == '0') || (value === 0) || (value === false))
        return "<img style='width:12px;' src='{% static 'admin/img/icon-no.svg' %}'> "
    else if ((value == 'True') || (value == 'true') || (value == '1') || (value === 1) || (value === true))
        return "<img style='width:12px;' src='{% static 'admin/img/icon-yes.svg' %}'> "
    else
        return "<img style='width:12px;' src='{% static 'admin/img/icon-unknown.svg' %}'> "
}

function custom_checkbox_pointer(obj, common, value) {
    if ((value == 'False') || (value == 'false') || (value == '0') || (value === 0) || (value === false))
        return "<img style='width:12px;cursor:pointer' src='{% static 'admin/img/icon-no.svg' %}'> "
    else if ((value == 'True') || (value == 'true') || (value == '1') || (value === 1) || (value === true))
        return "<img style='width:12px;cursor:pointer' src='{% static 'admin/img/icon-yes.svg' %}'> "
    else
        return "<img style='width:12px;cursor:pointer' src='{% static 'admin/img/icon-unknown.svg' %}'> "
}

function custom_checkbox_help(obj, common, value) {
    if ((value == 'False') || (value == 'false') || (value == '0') || (value === 0) || (value === false))
        return "<img style='width:12px;cursor:help' src='{% static 'admin/img/icon-no.svg' %}'> "
    else if ((value == 'True') || (value == 'true') || (value == '1') || (value === 1) || (value === true))
        return "<img style='width:12px;cursor:help' src='{% static 'admin/img/icon-yes.svg' %}'> "
    else
        return "<img style='width:12px;cursor:help' src='{% static 'admin/img/icon-unknown.svg' %}'> "
}

function custom_checkbox_yesno(obj, common, value) {
    if (value)
        return "<div style='color:green;'>{{_("Yes")|escapejs}}</div>";
    else
        return "<div style='color:red;'>{{_("No")|escapejs}}</div>";
}

function custom_checkbox_yesnonone(obj, common, value) {
    if ((value === "True") || (value === "true") || (value == '1') || (value === 1) || (value === true)) {
        return "<div style='color:green;'>{{_("Yes")|escapejs}}</div>";
    } else if ((value === "False") || (value === "false") || (value == '0') || (value === 0) || (value === false)) {
        return "<div style='color:red;'>{{_("No")|escapejs}}</div>";
    } else {
        return "";
    }
}

function template_carriagereturn(obj, common, value) {
    return '<div style="border:1px solid #000;height:15px;background-color: '+webix.template.escape(value)+'"></div>';
}

{# The text is escaped (webix_escape_text), then its line breaks become <br/>. #}
{# Handles Windows (\r\n), old MAC (\r) and Linux/UNIX (\n) line endings. #}
{# String.prototype.replaceAll is ES2021 and missing on Safari < 13.1 (iOS 12): #}
{# a global regex keeps old iPads working. Empty cells are a legit value. #}
function template_replace_newline(obj, common, value) {
    if (value === null || value === undefined) return "";
    return webix_escape_text(value).replace(/\r\n|\r|\n/g, "<br/>");
}

function template_colour_rgb(obj, common, value) {
    return '<div style="border:1px solid #000;height:15px;background-color: '+webix.template.escape(value)+'"></div>';
}

function custom_checkbox_default(obj, common, value) {
    if (value)
        return '<div title="{{_("Default")|escapejs}}"><i style="cursor:pointer" class="webix_icon fas fa-check-circle"></i></div>';
    else
        return ''
}

function custom_button_geo(obj, common, value) {
    if (value)
        return '<div title="{{_("Show on map")|escapejs}}"><i style="cursor:pointer" class="webix_icon fas fa-map-marker-alt"></i></div>';
    else
        return ''
}

function custom_button_cp(obj, common, value) {
    return '<div title="{{_("Duplicate element")|escapejs}}"><i style="cursor:pointer" class="webix_icon far fa-copy"></i></div>'
}

function custom_button_rm(obj, common, value) {
    return '<div title="{{_("Remove element")|escapejs}}"><i style="cursor:pointer" class="webix_icon far fa-trash-alt"></i></div>'
}

function custom_button_detail(obj, common, value) {
    return '<div title="{{_("Detail")|escapejs}}"><i style="cursor:pointer" class="webix_icon fas fa-external-link-square-alt"></i></div>'
}

// Runs callback(map) once the WebGIS widget is mounted and its layers are loaded.
// Polls every 500ms up to 5s; beyond that, shows a message instead of throwing.
// Prevents "Cannot read properties of undefined (reading 'goToWebgisPk')" when
// "go to map" is clicked before leaflet finishes init (setTimeout 300ms + layer AJAX).
function whenWebgisReady(callback) {
    var attempts = 0;
    var maxAttempts = 10;   // 10 x 500ms = 5s
    (function poll() {
        var map = $$("map");
        if (map && map.jontext !== undefined) {
            callback(map);
            return;
        }
        if (++attempts >= maxAttempts) {
            webix.message({
                type: "debug",
                expire: 5000,
                text: "{{_("Oops... the WebGIS is not ready. Wait for it to load and try again.")|escapejs}}"
            });
            return;
        }
        setTimeout(poll, 500);
    })();
}
