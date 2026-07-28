{# Webix filter management: set, init, reset #}
{% load filtersmerger_utils %}

if (webixAppliedFilters == undefined) {
    var webixAppliedFilters = {};
}

function setWebixFilter(app_model, filter_type, value){
    webixAppliedFilters[app_model][filter_type] = value;
}

function initWebixFilterPrefix(app_model){
    if (webixAppliedFilters[app_model] == undefined) {
        webixAppliedFilters[app_model] = {};
        {% for key, param in filter_params.items %}
        {% if param %}
         webixAppliedFilters[app_model]['{{ param }}'] = null;
        {% endif %}
        {%  endfor %}
    }
}

function resetWebixFilterPrefix(app_model){
    webixAppliedFilters[app_model] = {};
    {% for key, param in filter_params.items %}
    {% if param %}
    webixAppliedFilters[app_model]['{{ param }}'] = null;
    {% endif %}
    {%  endfor %}
    if('layer' in webixAppliedFilters[app_model]) {
        webixAppliedFilters[app_model]['layer'] = null;
    }
}

{% comment %}
Turn column filter values into the `qsets` payload the server expects.

This is the pure half of `<view_prefix>get_filters_qsets` (see include/list_filters.js): it
takes the column definitions and the raw values instead of reading them off a datatable, so a
caller that has no datatable yet can build the very same payload. That happens when a page
needs filtered data before the list is rendered, for instance a chart built from filters the
user left applied and that were restored from local storage.

`columns` is an array of `{id, serverFilterType}` and `values` maps a column id to its value.
{% endcomment %}
function webixQsetsFromColumns(columns, values) {
    var qsets = [];
    $.each(columns, function (index, el) {
        if (el === undefined || el.id === undefined) {
            return true;  // continue $.each
        }
        var value = values[el.id];
        if ((value === '') || (value === undefined) || (value === null)) {
            return true;  // continue $.each
        }
        if (el.serverFilterType == 'numbercompare') {
            var val = value;
            val = val.split(' ').join('');
            val = val.split(';')
            $.each(val, function (index, filter_txt) {
                filter_txt = filter_txt.replace(',','.')
                if (isNumberCheck(filter_txt)) {
                    qsets.push({'path': el.id, 'val': filter_txt});
                } else if ((filter_txt.substring(0, 2) == '>=') && (isNumberCheck(filter_txt.substring(2)))) {
                    qsets.push({'path': el.id + '__gte', 'val': filter_txt.substring(2)});
                } else if ((filter_txt.substring(0, 2) == '<=') && (isNumberCheck(filter_txt.substring(2)))) {
                    qsets.push({'path': el.id + '__lte', 'val': filter_txt.substring(2)});
                } else if ((filter_txt.substring(0, 1) == '>') && (isNumberCheck(filter_txt.substring(1)))) {
                    qsets.push({'path': el.id + '__gt', 'val': filter_txt.substring(1)});
                } else if ((filter_txt.substring(0, 1) == '<') && (isNumberCheck(filter_txt.substring(1)))) {
                    qsets.push({'path': el.id + '__lt', 'val': filter_txt.substring(1)});
                }
            })
        } else if ((el.serverFilterType=='') || (el.serverFilterType==undefined)) {
            qsets.push({'path': el.id, 'val': value});
        } else {
            qsets.push({'path': el.id + '__' + el.serverFilterType, 'val': value});
        }
    });

    return {
        'operator': 'AND',
        'qsets': qsets
    }
}
