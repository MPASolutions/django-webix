{% load django_webix_utils static i18n filtersmerger_utils %}

{# reads columns and values off the datatable, then delegates the translation to webixQsetsFromColumns (include/utils/filters.js) so that callers without a datatable can build the same payload #}
function {{ view_prefix }}get_filters_qsets() {
    var datatable = $$('{{ view_prefix }}datatable');
    if (datatable === undefined) {
        return {'operator': 'AND', 'qsets': []};
    }
    var columns = datatable.getColumns(true);
    var values = {};
    $.each(columns, function (index, el) {
        if (el === undefined || el.id === undefined) {
            return true;  // continue $.each
        }
        var ds_filter = datatable.getFilter(el.id);
        if ((ds_filter != null) && (ds_filter != undefined)) {
            values[el.id] = (ds_filter.getValue != undefined) ? ds_filter.getValue() : ds_filter.value;
        }
    });
    return webixQsetsFromColumns(columns, values);
}


function {{ view_prefix }}is_active_otf_filter() {
    var key = '{{ model_name }}';
    if (typeof otf_filter !== "undefined") {
        if (otf_filter[key] != undefined) {
            if (otf_filter[key]['list'] != undefined) {
                if (otf_filter[key]['list']['active']) {
                    return true;
                }
            }
        }
    }
    return false;
}

function {{ view_prefix }}is_present_otf_filter() {
    var key = '{{ model_name }}';
    if (typeof otf_filter !== "undefined") {
        if (otf_filter[key] != undefined) {
            if (otf_filter[key]['list'] != undefined) {
                if (otf_filter[key]['list']['json'] != undefined) {
                    return true;
                }
            }
        }
    }
    return false;
}

function {{ view_prefix }}get_otf_filter() {
    var key = '{{ model_name }}';
    if (typeof otf_filter !== "undefined") {
        if (otf_filter[key] != undefined) {
            if (otf_filter[key]['list'] != undefined) {
                if (otf_filter[key]['list']['json'] != undefined) {
                    return otf_filter[key]['list']['json'];
                }
            }
        }
    }
    return undefined;
}

function {{ view_prefix }}deactivate_otf_filter() {
    var key = '{{ model_name }}';
    if (typeof otf_filter !== "undefined") {
        if (otf_filter[key] != undefined) {
            if (otf_filter[key]['list'] != undefined) {
                otf_filter[key]['list']['active'] = false;
                return true;
            }
        }
    }
    return false;
}

function {{ view_prefix }}apply_filters() {
    var extra = ''
    if ({{ view_prefix }}is_active_otf_filter()) {
        extra = '+';
    }
    var advanced_filter_count = '0';
    {% with param='DjangoAdvancedWebixFilter'|request_filter_param %}
    {% if param and model_name %}
    var waf = webixAppliedFilters['{{ model_name }}'];
    if (waf!=undefined) {
        var advanced_filter = waf['{{ param }}'];
        if (advanced_filter) {
            advanced_filter_count = advanced_filter.split(',').length
        }
    }
    {% endif %}
    {% endwith %}
    if (extra != '' && advanced_filter_count == '0') {
        advanced_filter_count = '';
    }
    $('#{{ view_prefix }}django_webix_filter_counter').text(advanced_filter_count + extra);
    var filter_view = $$('{{ view_prefix }}filter');
    var datatable_view = $$('{{ view_prefix }}datatable');
    if (filter_view === undefined || datatable_view === undefined) {
        return;
    }
    filter_view.setValue('1');
    datatable_view.filterByAll();
}

function {{ view_prefix }}remove_filters() {
    {{ view_prefix }}restore_initial_state();
    {{ view_prefix }}restore_state_grid();
    {{ view_prefix }}apply_filters();
}
