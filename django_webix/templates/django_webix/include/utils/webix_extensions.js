{# Custom Webix UI components, datafilters, sort and filter utilities, webix API patches #}
{% load i18n %}

webix.protoUI({
    name: "tootipButton",
    $cssName: "button",
    $init: function (obj) {
        if (obj.tooltip) {
            var tooltip = obj.tooltip;
            {# the tooltip is a webix template, so its text comes with HTML entities: the title shows it decoded #}
            if (typeof tooltip === "string") {
                var decoder = document.createElement("textarea");
                decoder.innerHTML = tooltip;
                tooltip = decoder.value;
            }
            this.$view.title = tooltip;
        }
    }
}, webix.ui.button)

{% include "django_webix/include/utils/_page_master_checkbox.js" %}
{% include "django_webix/include/utils/_fix_checksuggest_select_all.js" %}
{% include "django_webix/include/utils/_escape_values.js" %}
{% include "django_webix/include/utils/_fit_options.js" %}

webix.ui.datafilter.rowsCount = webix.extend({
    refresh: function (master, node, value) {
        node.firstChild.innerHTML = master.count();
    }
}, webix.ui.datafilter.summColumn)

webix.ui.datafilter.avgColumn = webix.extend({
    refresh: function (master, node, value) {
        var result = 0;
        master.mapCells(null, value.columnId, null, 1, function (value) {
            value = value * 1;
            if (!isNaN(value))
                result += value;
            return value;
        });

        node.firstChild.innerHTML = Math.round(result / master.count());
    }
}, webix.ui.datafilter.summColumn)

function sortFloat(a, b) {
    a = parseFloat(a.data6);
    b = parseFloat(b.data6);
    return a > b ? 1 : (a < b ? -1 : 0);
}

function floateditor(obj, common, value, config) {
    var anno = config.id.replace('menu_','');
    var lock = obj[config.id+'_lock'];
    value = webix.template.escape(value);
    if (lock!=true) {
        var floaticon = "<div title='{{_("Click and change")|escapejs}}'> " + value + "&nbsp;&nbsp;&nbsp;<span style='float:right;margin-top:3px;text-align:right;' class='webix_icon far fa-edit'></span></div>";
    } else {
        var floaticon = "<div title='{{_("Locked data")|escapejs}}'> " + value + "</div>";
    }
    return floaticon;
}

function filter_icontains(item, value) {
    if (item.value.toString().toLowerCase().indexOf(value.toLowerCase()) >= 0)
        return true;
    return false;
}

function update_geo_ewkt_point(geo_field_selector){
    //'SRID=32632;POINT (663156.5901635507 5099188.654177771)'
    if ( ($$(selector + '_long')!='') && ($$(selector + '_lat')!='') && ($$(selector + '_srid')!='') ) {
        $$(selector).setValue('SRID='+$$(selector + '_srid').getValue()+';POINT ('+$$(selector + '_long').getValue()+' '+$$(selector + '_lat').getValue()+')');
    }
}

function i18nNumberFormat(decimalSize) {
    return webix.Number.numToStr({
        groupDelimiter: webix.i18n.groupDelimiter,
        groupSize: webix.i18n.groupSize,
        decimalDelimiter: webix.i18n.decimalDelimiter,
        decimalSize: decimalSize,
        minusPosition: webix.i18n.minusPosition,
        minusSign: webix.i18n.minusSign
    })
}

function geo_change(geo_type, field_name){
    /*
    str = 'Content(cap)(cap2)(cap3)'
    str.match(/(\(.*?\))/g)
    var i = $(this).attr("id").match(/(?:-\d+)?(-\d+-)/);
    //'SRID=32632;POINT (663156.5901635507 5099188.654177771)'
    var str = $$(geo_field_selector).getValue()
    let pattern = /SRID=(?P<srid>-?\d+);POINT \((?P<longitude>-?\d+\.\d+) (?P<latitude>-?\d+\.\d+)\)/g
    str.match(pattern);
    let arr = patter.exec( str );
  return arr[1];
     */
}
var editheadericon = "<span title='{{_("Editable column")|escapejs}}' style='float:right;margin-top:7px;text-align:right;cursor:help' class='webix_icon fas fa-pencil-alt'></span>";

{# webix.storage.local.clear() dereferences window.localStorage without any guard, #}
{# unlike put/get/remove. Browsers that hide or forbid local storage (Safari with #}
{# blocked cookies, privacy extensions, lockdown mode) make it throw and abort the #}
{# whole calling script: the login page stays blank, the logout request is never sent. #}
webix.storage.local.clear = function () {
    try {
        if (window.localStorage)
            window.localStorage.clear();
    } catch (e) {
        // local storage unavailable or blocked by the browser: nothing to clear
    }
};
