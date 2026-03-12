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
