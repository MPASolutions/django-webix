{# Custom Webix UI components, datafilters, sort and filter utilities #}
{% load i18n %}

webix.protoUI({
    name: "tootipButton",
    $cssName: "button",
    $init: function (obj) {
        if (obj.tooltip)
            this.$view.title = obj.tooltip;
    }
}, webix.ui.button)

webix.ui.datafilter.dataListCheckbox = webix.extend({
    refresh: function (master, node, config) {
        node.onclick = function () { // NOTA uncheck lo fa su tutto invece di solo quello che vede filtrato
            this.getElementsByTagName("input")[0].checked = config.checked = !config.checked;
            var column = master.getColumnConfig(config.columnId);
            var checked = config.checked ? column.checkValue : column.uncheckValue;

            var range = master.data.getIndexRange(master.data.$min, master.data.$max);
            for (var i = 0; i < range.length; i++) {
                var obj = range[i];
                obj[config.columnId] = checked;
                master.callEvent("onCheck", [obj.id, config.columnId, checked]);
            }
            master.refresh();
        };
    },
    render: function (master, config) {
        return "<input type='checkbox' " + (config.checked ? "checked='1'" : "") + "> {{_("All")|escapejs}}";
    }
}, webix.ui.datafilter.masterCheckbox);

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
