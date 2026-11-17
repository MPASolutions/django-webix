{% load django_webix_utils static i18n filtersmerger_utils %}
{% get_request_filter_params %}  // spatial_filter_params and extra_filter_params removal

{% block webix_content %}

{% block context_cleaner %}
webix.ui([], $$("{{ webix_container_id }}"));
{% endblock %}

{% block history_url %}
    {% webix_history_enable as history_enable %}
    /*
    function set_history_url(){
    {% if history_enable %}
        extra_url = '?state={{ request.get_full_path }}';
        if ($$('main_content_right') != undefined) {
        extra_url += '&tab=' + $$('main_content_right').getValue();
        }
       // history.pushState(null, null, extra_url);
    {% endif %}
    }
    */
{% endblock %}

{% if model %}
initWebixFilterPrefix('{{ model|getattr:'_meta'|getattr:'app_label'}}.{{ model|getattr:'_meta'|getattr:'model_name'}}');
{% endif %}

{% block filter_options %}
    {% for field_name, choices_filter in choices_filters.items %}
        var {{ field_name }}_options = {{ choices_filter|safe }}
    {% endfor %}
{% endblock %}

{% block toolbar_navigation %}
{% if title %}
$$("{{ webix_container_id }}").addView({
    id: '{{ view_prefix }}main_toolbar_navigation',
    view: "toolbar",
    margin: 5,
    //autoheight:true, // to remove!!!
    cols: [
        {
            id: '{{ view_prefix }}filter',
            view: "text",
            value: "0", // disable by default
            hidden: true,
        },

        {
            id: '{{ view_prefix }}title',
            view: "template",
            type: "header",
            borderless: true,
            template: '<div style="width:100%; text-align:center;"><span style="text-align:center;"><strong>{{ title|escape_webix|escapejs }}</strong></span></div>'
        },
        {% if is_json_loading %}
        {
            id: '{{ view_prefix }}_filter_extra',
            view: "button",
            label: '{% if request.user_agent.is_mobile %}<div title="{{_("Extra filters removal")|escapejs}}"><i style="cursor:pointer" class="webix_icon far fa-trash-alt"></i><i style="cursor:pointer" class="webix_icon far fa-filter"></i></div>{% else %}{{_("Extra filters removal")|escapejs}}{% endif %}',
            width: {% if request.user_agent.is_mobile %}60{% else %}200{% endif %},
            hidden: true,
            click: function (id, event) {
                {% if model %}
                {% for key, param in extra_filter_params.items %}{% if param %}
                setWebixFilter('{{ model|getattr:'_meta'|getattr:'app_label'}}.{{ model|getattr:'_meta'|getattr:'model_name'}}', '{{ param }}', null);
                {% endif %}{% endfor %}
                {% endif %}
                load_js('{{ url_list|safe }}', undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending = true);
            }
        },
        {
            id: '{{ view_prefix }}_filter_geo',
            view: "button",
            label: "{{_("Geographic filter removal")|escapejs}}",
            type: "icon",
            width: 200,
            hidden: true,
            icon: "far fa-trash-alt",
            click: function (id, event) {
                {% if model %}
                {% for key, param in spatial_filter_params.items %}{% if param %}
                setWebixFilter('{{ model|getattr:'_meta'|getattr:'app_label'}}.{{ model|getattr:'_meta'|getattr:'model_name'}}', '{{ param }}', null);
                {% endif %}{% endfor %}
                {% endif %}
                load_js('{{ url_list|safe }}', undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending = true);
            }
        },
        {% if is_installed_django_webix_filter and is_enabled_django_webix_filter %}
        {
            id: '{{ view_prefix }}_filter_advanced',
            view: "button",
            label: "{{_("Advanced filter")|escapejs}} <div class='webix_badge' style='background-color: #ff8839 !important;' id='{{ view_prefix }}django_webix_filter_counter'>0</div>",
            type: "icon",
            width: 180,
            icon: "far fa-filter",
            click: function (id, event) { // (lnk, hide, area, method, data)
                {# last argument is enableHistory: the popup must not become the dashboard state, otherwise a page reload restores the popup instead of the list #}
                load_js('{% url 'dwfilter.webixfilter.list_model' app_label=app_label model_name=module_name %}?_popup', undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending = true, undefined, undefined, undefined, undefined, false);
            }
        },
        {% endif %}
        {% endif %}
    ]
});

{% if is_json_loading %}

{% if model %}
if (
    false
    {% for key, param in extra_filter_params.items %}{% if param %}
    || (webixAppliedFilters['{{ model|getattr:'_meta'|getattr:'app_label'}}.{{ model|getattr:'_meta'|getattr:'model_name'}}']['{{ param }}'] != null)
    {% endif %}{% endfor %}
) {
    $$('{{ view_prefix }}_filter_extra').show();
}
if (
    false
    {% for key, param in spatial_filter_params.items %}{% if param %}
    || (webixAppliedFilters['{{ model|getattr:'_meta'|getattr:'app_label'}}.{{ model|getattr:'_meta'|getattr:'model_name'}}']['{{ param }}'] != null)
    {% endif %}{% endfor %}
) {
    $$('{{ view_prefix }}_filter_geo').show();
}
{% endif %}
{% endif %}

{% endif %}
{% endblock %}

{% if failure_change_blocking_objects %}
    {% include "django_webix/include/list_failure_blocking_objects.js"  with failure_blocking_objects=failure_change_blocking_objects %}
{% else %}
    {% if failure_change_related_objects %}
        {% block failure_related_objects %}
            {% include "django_webix/include/list_failure_related_objects.js" with failure_related_objects=failure_change_related_objects %}
        {% endblock %}
    {% else %}

        {% block objects_list %}
        {% if not is_json_loading %}
        var {{ view_prefix }}objects_list = [
            {% for obj in objects_datatable %}
            {status: 0,
            {% for key, value in obj.items %}
            {{ key }}: "{{ value|format_list_value|escapejs }}"{% if not forloop.last %}, {% endif %}
            {% endfor %}
            {% block extra_columns %}{% endblock %}
            }{% if not forloop.last %}, {% endif %}
            {% endfor %}
        ]
        {% endif %}
        {% endblock %}

        {% if is_editable %}
        var {{ view_prefix }}row_edit = undefined;
        var {{ view_prefix }}row_edit_data_before = undefined;
        var {{ view_prefix }}fields_editable = {{fields_editable|safe}};
        {% endif %}

        {% if is_json_loading %}
        {% include "django_webix/include/list_filters.js" %}
        {% endif %}

        {% block datatable %}

        {% if is_enable_column_webgis %}
        {% for layer in layers %}
        function custom_button_geo_{{layer.codename}}(obj, common, value) {
            {# we are making a controls as a string because the source may be string #}
            if (String(obj.{{ layer.geofieldname }}_available).toLowerCase() == "true")
                return '<div title="{{_("Go to map")|escapejs}} ({{layer.layername}})"><i style="cursor:pointer" class="webix_icon far fa-map-marker-alt"></i></div>';
            else
                return '<div title="{{_("Geometry does not exist")|escapejs}}"><i style="cursor:not-allowed" class="webix_icon far fa-map-marker-alt-slash"></i></div>'
        }
        {% endfor %}
        {% endif %}

        {% if has_delete_permission and is_enable_column_delete and column_delete_hidden_field %}
        /**
         * Delete command of a row, hidden where the row field column_delete_hidden_field is true.
         */
        function {{ view_prefix }}custom_button_rm(obj, common, value) {
            {# we are making a controls as a string because the source may be string #}
            if (String(obj.{{ column_delete_hidden_field }}).toLowerCase() == "true")
                return '';
            return custom_button_rm(obj, common, value);
        }
        {% endif %}

        {%  if is_json_loading %}
        var {{ view_prefix }}initial_page = 0;
        //if TODO set initial page
        if ( {{ view_prefix }}get_state()!=undefined) {
            {{ view_prefix }}initial_page = {{ view_prefix }}get_state()['page'];
        }
        {% endif %}


        {% include "django_webix/include/list_pager.js" %}


        {%  if is_json_loading %}
        {% include "django_webix/include/list_state.js" %}
        var {{ view_prefix }}_first_load = true;
        {% endif %}

        {% comment %}
        State for shift+click range selection on the checkbox column:
        - last_checked_row: the row the user last checked, used as the anchor
          when a later click is shift-clicked;
        - shift_pressed_on_checkbox: whether the user is holding shift on the
          current click. Set in the mousedown handler (which receives the real
          browser event) and read in onCheck (which does not).
        {% endcomment %}
        var {{ view_prefix }}_last_checked_row = null;
        var {{ view_prefix }}_shift_pressed_on_checkbox = false;

        {% include "django_webix/include/utils/_page_master_checkbox.js" %}

        $$("{{ webix_container_id }}").addView({
            id: '{{ view_prefix }}datatable',
            view: "datatable",
            {% if adjust_row_height %}
            fixedRowHeight: false,
            {% endif %}
            sort:"multi",
            select: "row",
            resizeColumn: true,
            {% block datatable_headermenu %}
            headermenu: {width: 250},
            {% endblock %}
            {% if is_editable %}
            editable:true,
            editaction: "custom",
            {% endif %}
            {% block right_split %}
            rightSplit:2,
            {% endblock %}
            {% block left_split %}
            leftSplit:1,
            {% endblock %}
            columns: escape_datatable_columns([
                {
                    id: "checkbox_action",
                    header: [
                        {content: "headerMenu"},
                        {content:"pageMasterCheckbox" , contentId:"id_{{ view_prefix }}master_checkbox"},
                    ],
                    template: "{common.checkbox()}",
                    tooltip: false,
                    headermenu: false,
                    width: 40,
                    minWidth: 40,
                    maxWidth: 40,
                    css: 'locked_column'
                },
                {% block datatable_columns %}
                {% for field in fields %}
                {{ field.datalist_column|safe }},
                {% endfor %}
                {% endblock %}
                {% block datatable_columns_commands %}
                {% if is_enable_column_webgis %}
                    {% for layer in layers_columns %}
                        {
                            id: "cmd_gotomap_{{layer.codename}}",
                            // header: '<span title="{{_("Go to map")|escapejs}} ({{layer.layername}})" class="webix_icon fas fa-map-marked-alt"></span>',
                            header: '',
                            headermenu: false,
                            width:40,
                            tooltip: false,
                            template: custom_button_geo_{{layer.codename}}
                        },
                    {% endfor %}
                {% endif %}
                {
                    id: "cmd_cp",
                    {% if is_json_loading %}
                    header: [
                        { text: '<div class="webix_view webix_control webix_el_button webix_secondary"><div title="{{_("Remove filters") }}" class="webix_el_box"><button id="button_filter_datatable" type="button" class="webix_button webix_img_btn" style="line-height:24px;" onclick="{{ view_prefix }}remove_filters(\'{{ model_name }}\');"><span class="webix_icon fas fa-undo"></span></button></div></div>', colspan: 2},
                        { text: '<div class="webix_view webix_control webix_el_button webix_secondary"><div title="{{_("Apply filters") }}" class="webix_el_box"><button id="button_filter_datatable" type="button" class="webix_button webix_img_btn" style="line-height:24px;" onclick="{{ view_prefix }}apply_filters(\'{{ model_name }}\');">{{_("Filter") }}</button></div></div>', colspan: 2},
                        {% if header_rows > 2 %}{ text:"", rowspan: {{header_rows|add:-2}} , colspan: 2}{% endif %}
                    ],
                    {% else %}
                    header: "",
                    {% endif %}
                    headermenu: false,
                    width: 40,
                    tooltip: false,
                    template: {% if has_add_permission and is_enable_column_copy %}custom_button_cp{% else %}'<div><i style="cursor:pointer" class="webix_icon far"></i></div>'{% endif %},
                    css: 'locked_column'
                },
                {
                    id: "cmd_rm",
                    header: "",
                    headermenu: false,
                    width: 40,
                    tooltip: false,
                    template: {% if has_delete_permission and is_enable_column_delete %}{% if column_delete_hidden_field %}{{ view_prefix }}custom_button_rm{% else %}custom_button_rm{% endif %}{% else %}'<div><i style="cursor:pointer" class="webix_icon far"></i></div>'{% endif %},
                    css: 'locked_column'
                }
                {% endblock %}
            ]),
            {%  if is_json_loading %}
            datafetch: {{ paginate_count_default }},
            pager: "{{ view_prefix }}datatable_pager",
            url: {
                $proxy: true,
                source: "{{ url_list|safe }}{% if '?' in url_list %}&{% else %}?{% endif %}json",
                load: function (view, params) {
                        {% if model %}
                        var _params = webixAppliedFilters['{{ model|getattr:'_meta'|getattr:'app_label'}}.{{ model|getattr:'_meta'|getattr:'model_name'}}'];
                        {% else %}
                        var _params = {};
                        {% endif %}

                        // elaborate paging
                        var _count = {{ paginate_count_default }};
                        var _start = 0;
                        if ((params) && (params.count)) {
                            _count = params.count;
                        }
                        if ((params) && (params.start)) {
                            _start = params.start;
                        }
                        _params.start = _start;
                        _params.count = _count;
                        // elaborate filters
                        _params.filters = JSON.stringify({{ view_prefix }}get_filters_qsets());

                        // elaborate sort
                        _params.sort = [];
                        sort = $$('{{ view_prefix }}datatable').getState().sort;
                        if (sort!=undefined) {
                            if (sort.length == undefined) {
                                sort = [sort];
                            }
                            for (let i = 0; i < sort.length; i++) {
                                if (sort[i].dir == 'desc') {
                                    _params.sort.push('-' + sort[i].id)
                                } else {
                                    _params.sort.push('' + sort[i].id)
                                }
                            }
                        }
                        return webix.ajax().bind(view).post(this.source, $.param(_params))
                            .then(function (data) {
                                var _data = data.json();
                                $$('{{ view_prefix }}datatable').view_count = _data.data.length;
                                $$('{{ view_prefix }}datatable').view_count_total = _data.total_count;
                                if (_data.total_count > {{ paginate_count_default }}){
                                    $$('{{ view_prefix }}datatable_pager').show();
                                    $$('{{ view_prefix }}datatable_pager_goto').show();
                                } else {
                                    $$('{{ view_prefix }}datatable_pager').hide();
                                    $$('{{ view_prefix }}datatable_pager_goto').hide();
                                }
                                // counter
                                {{ view_prefix }}update_counter();
                                // load footer data
                                {% if is_enable_footer %}
                                    if (_start==0) { {# footer only for first page #}
                                        // load data for footer
                                        var _params_footer = JSON.parse(JSON.stringify(_params)); {# deep copy #}
                                        _params_footer.only_footer = true;
                                        webix.ajax().post("{{ url_list|safe }}{% if '?' in url_list %}&{% else %}?{% endif %}json", $.param(_params_footer))
                                            .then(function (data) {
                                                var _data = data.json();
                                                for (var field_name in _data.footer) {
                                                    var format = $$('{{ view_prefix }}datatable').getColumnConfig(field_name.replace('_footer', '')).footer[0].format;
                                                    var format_col = $$('{{ view_prefix }}datatable').getColumnConfig(field_name.replace('_footer', '')).format;
                                                    var text = _data.footer[field_name];
                                                    if (format !== undefined){
                                                        text = format(text)
                                                    } else if(format_col !== undefined){
                                                        text = format_col(text)
                                                    }
                                                    $$('{{ view_prefix }}datatable').getColumnConfig(field_name.replace('_footer', '')).footer[0].text = text;
                                                    {# adjust css of footer #}
                                                    var css_col = $$('{{ view_prefix }}datatable').getColumnConfig(field_name.replace('_footer', '')).css;
                                                    if($$('{{ view_prefix }}datatable').getColumnConfig(field_name.replace('_footer', '')).footer[0].css === undefined){
                                                        $$('{{ view_prefix }}datatable').getColumnConfig(field_name.replace('_footer', '')).footer[0].css = css_col;
                                                    }
                                                }
                                        {# On a hidden datatable refreshColumns drops the column nodes and the next onViewShow scrolls before recreating them: refresh when it is shown again. #}
                                        var dt = $$('{{ view_prefix }}datatable');
                                        if (dt.isVisible()) {
                                            dt.refreshColumns();
                                        } else if (!dt.footer_refresh_event) {
                                            dt.footer_refresh_event = dt.attachEvent("onViewShow", function () {
                                                if (!dt.isVisible()) {
                                                    return;
                                                }
                                                dt.detachEvent(dt.footer_refresh_event);
                                                dt.footer_refresh_event = null;
                                                dt.refreshColumns();
                                            });
                                        }
                                        })
                                    }
                                {% endif %}
                                return data;
                            })
                            .fail(function (err) {
                            })
                            .finally(function (){
                            });
                }
            },
            {% else %}
            data: {{ view_prefix }}objects_list,
            {% endif %}
            navigation: true,
            checkboxRefresh: true,
            {% if is_enable_footer %}
            footer: true,
            {% endif %}
            onMouseMove:{},
            on: {
                onStructureLoad: function () {
                    {# a fillspace column without minWidth shrinks to the Webix default of 20px when the fixed columns fill the table: keep at least its header readable #}
                    this.config.columns.forEach(function (column) {
                        if (!column.fillspace || column.minWidth) return;
                        var header = (Array.isArray(column.header) ? column.header : [column.header]).map(function (cell) {
                            return cell && (cell.text !== undefined ? cell.text : (typeof cell === "string" ? cell : ""));
                        }).filter(function (text) {
                            return text && !/<input|<select/.test(text);
                        }).join(" ").replace(/<[^>]+>/g, "");
                        column.minWidth = Math.max(80, webix.html.getTextSize(header, "webix_hcell").width + 20);
                    });
                },
                {% block datatable_on %}
                onMouseMoving: function (ev) {
                    {# Apply the hover CSS at most once per animation frame (~60Hz). Without this the mousemove event fires far more often and the constant DOM writes can drop user clicks. #}
                    {# Compare row ids, not the cell objects returned by locate(): a new object on every move repainted the table while the button was held, so the click never fired. #}
                    var cell = this.locate(ev);
                    var id = cell ? cell.row : null;
                    if (id === this.last_used_id) return;
                    var self = this;
                    var prev_id = this.last_used_id;
                    this.last_used_id = id;
                    if (this._hover_raf) return;
                    this._hover_raf = (window.requestAnimationFrame || function (cb) { return setTimeout(cb, 16); })(function () {
                        self._hover_raf = null;
                        {# the list may have been replaced (e.g. a row action loading another page) before this frame #}
                        if (self.$destructed) return;
                        if (prev_id === self.last_used_id) return;
                        if (prev_id) {
                            self.removeRowCss(prev_id, "hover");
                        }
                        if (self.last_used_id) {
                            self.addRowCss(self.last_used_id, "hover");
                        }
                    });
                },
                onBeforeSelect: function (data, preserve) {
                    {# A click on the checkbox cell must only toggle the check. Returning false here stops Webix from also selecting the row (which could navigate to the update form). #}
                    if (data && data.column == 'checkbox_action') return false;
                    return true;
                },
                onCheck: function (row, column, state) {
                    if (column == 'checkbox_action') {
                        if ({{ view_prefix }}_shift_pressed_on_checkbox && {{ view_prefix }}_last_checked_row != null && {{ view_prefix }}_last_checked_row != row) {
                            var ids_order = [];
                            this.data.each(function (obj) { if (obj) ids_order.push(obj.id); });
                            var i_anchor = ids_order.indexOf({{ view_prefix }}_last_checked_row);
                            var i_target = ids_order.indexOf(row);
                            if (i_anchor >= 0 && i_target >= 0) {
                                var from = Math.min(i_anchor, i_target);
                                var to = Math.max(i_anchor, i_target);
                                for (var i = from; i <= to; i++) {
                                    var rid = ids_order[i];
                                    if (rid == row) continue;
                                    var item = this.getItem(rid);
                                    if (item && item.checkbox_action != state) {
                                        item.checkbox_action = state;
                                        if (state) this.addRowCss(rid, "selected");
                                        else this.removeRowCss(rid, "selected");
                                    }
                                }
                                this.refresh();
                            }
                        }
                        {{ view_prefix }}_last_checked_row = row;
                        {{ view_prefix }}_shift_pressed_on_checkbox = false;

                        {# Run the master-checkbox sync and the counter update on the next tick. They both repaint parts of the table, and doing it now would block the next user click when the user is checking rows quickly. #}
                        var self = this;
                        var master_content_id = "id_{{ view_prefix }}master_checkbox";
                        webix.delay(function () {
                            var dfilter = webix.ui.datafilter.pageMasterCheckbox;
                            var header_content = self.getHeaderContent(master_content_id);
                            if (state == 0) {
                                if (header_content && header_content.isChecked && header_content.isChecked() == true) {
                                    if (dfilter && typeof dfilter.pageMasterVisual === "function") {
                                        dfilter.pageMasterVisual(self, master_content_id, false);
                                    }
                                }
                                if ($$('{{ view_prefix }}select_all_checkbox') != undefined) {
                                    $$('{{ view_prefix }}select_all_checkbox').setValue(0);
                                }
                            } else if (state == 1 && header_content && header_content.isChecked && header_content.isChecked() == false) {
                                var pager_id = self.config.pager;
                                var has_pager = !!(pager_id && $$(pager_id));
                                var page = has_pager ? self.getPage() : 0;
                                var size;
                                if (self.config.datafetch) {
                                    size = self.config.datafetch;
                                } else if (has_pager) {
                                    size = $$(pager_id).config.size;
                                } else {
                                    size = self.count();
                                }
                                var page_from = page * size;
                                var page_to = page_from + size;
                                var page_total = 0;
                                var page_checked = 0;
                                var idx = 0;
                                self.data.each(function (obj) {
                                    if (obj && idx >= page_from && idx < page_to) {
                                        page_total += 1;
                                        if (obj.checkbox_action) page_checked += 1;
                                    }
                                    idx += 1;
                                });
                                if (page_total > 0 && page_checked === page_total) {
                                    if (dfilter && typeof dfilter.pageMasterVisual === "function") {
                                        dfilter.pageMasterVisual(self, master_content_id, true);
                                    }
                                }
                            }
                        }, null, [], 0);
                    }
                    if (state==1){
                       this.addRowCss(row, "selected");
                    } else {
                       this.removeRowCss(row, "selected");
                    }
                    webix.delay({{ view_prefix }}update_counter, null, [], 0);
                },
                {% if is_json_loading %}
                onBeforeFilter: function (id) {
                    if ({{ view_prefix }}_first_load==true) return false;
                    if ($$('{{ view_prefix }}filter').getValue() == '0') {
                        return false
                    } else {
                        if ($$("{{ view_prefix }}datatable").getFilter(id)) {
                            $$("{{ view_prefix }}datatable").getFilter(id).disabled = true;
                        }
                    }
                },
                onAfterFilter: function () {
                    var columns = this.config.columns;
                    columns.forEach(function (obj) {
                        if ($$("{{ view_prefix }}datatable").getFilter(obj.id)) {
                            $$("{{ view_prefix }}datatable").getFilter(obj.id).disabled = false;
                        }
                    });
                    $$('{{ view_prefix }}filter').setValue('0');
                },
                {% endif %}
                onBeforeLoad: function () {
                   // set_history_url();
                    {%  if is_json_loading %}
                    if ({{ view_prefix }}_first_load==true) return false;
                    {%  endif %}
                    this.showOverlay("<img src='{% static 'django_webix/loading.gif' %}'>");
                },
                onAfterLoad: function () {

                    {% if not is_json_loading %}
                    $$('{{ view_prefix }}datatable').view_count = {{ view_prefix }}objects_list.length;
                    $$('{{ view_prefix }}datatable').view_count_total = {{ view_prefix }}objects_list.length;
                    {% else %}
                    $$('{{ view_prefix }}filter').setValue('0');
                    {% if adjust_row_height %}
                        this.adjustRowHeight(); // for multirows
                    {% endif %}

                    if ({{ view_prefix }}_first_load==false) {
                        if (( {{ view_prefix }}get_state()!=undefined)  && ({{ view_prefix }}get_state()['page'] != {{ view_prefix }}get_state_ui()['page'] )) {
                            {{ view_prefix }}restore_state_page(); {# set page: another call to server #}
                        } else {
                            {{ view_prefix }}restore_scroll_position();
                            function sleep (time) {
                              return new Promise((resolve) => setTimeout(resolve, time));
                            } {#  enable ui customization only after second #}
                            sleep(100).then(() => {
                                if (typeof {{ view_prefix }}enable_datatable_custom_ui === "function") {
                                    {{ view_prefix }}enable_datatable_custom_ui();
                                    }
                            });
                        }
                    }
                    {% endif %}
                    this.hideOverlay();

                },
                onItemDblClick: function (id, e, trg) {
                    {# Ignore double clicks on the checkbox column, otherwise the user clicking the checkbox twice quickly would open the update form. #}
                    if (id.column == 'checkbox_action') return;
                    var el = $$('{{ view_prefix }}datatable').getSelectedItem();
                    {% block datatable_onitemdoubleclick %}
                    {% if is_enable_row_click and type_row_click == 'double' %}

                    {% if is_editable %}if (!{{ view_prefix }}fields_editable.includes(id.column)){ {% endif %}
                    load_js('{{ url_update|safe }}'.replace('0', el.{{column_id}}), undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending=true);
                    {% if is_editable %} }
                    {% endif %}

                    {% endif %}
                    {% endblock %}
                },
                {% if is_editable %}
                onAfterEditStop: function(values, editor, ignoreUpdate) {
                    var el = this.getItem(editor.row);
                    _params = {'pk': el.id}
                    {{ view_prefix }}fields_editable.forEach(function (field_name) {
                        _params[field_name.split('__')[0]] = el[field_name];
                    })
                    function always_save(msg){
                        if (msg.status==true){
                            {# with update_row_after_edit the server sends back the whole row, computed columns included #}
                            if (msg.row != undefined && msg.row != null) {
                                $$('{{ view_prefix }}datatable').updateItem(editor.row, msg.row);
                            }
                            return true
                        } else {
                            update = {};
                            update[editor['column']]=values.old;
                            $$('{{ view_prefix }}datatable').updateItem(editor.row, update);
                            return false
                        }
                    }
                    function fail_edit(xhr, textStatus){
                        if(xhr.status === 403){
                            webix.alert('{{_("You do not have permission to edit this item")|escapejs}}')
                        }else{
                            webix_ajax_error_alert(xhr, textStatus);
                        }
                    }
                    load_js('{{ url_list|safe }}{% if '?' in url_list %}&{% else %}?{% endif %}update', undefined, undefined, 'POST', _params, undefined, 'json', false, undefined, fail_edit, always_save, undefined, undefined, false);
                },
                {% endif %}
                onColumnResize:function(id,newWidth,oldWidth,user_action){
                    {% if adjust_row_height %}
                        this.adjustRowHeight();
                    {% endif %}
                    },
                onItemClick: function (id, e, trg) {
                    {# Clicks on the checkbox column are already toggled by the mousedown handler at the end of this template. Skip the rest of onItemClick (edit cell, navigation, etc) to avoid interfering. #}
                    if (id.column == 'checkbox_action') return;
                    var el = $$('{{ view_prefix }}datatable').getSelectedItem();

                    {% block datatable_onitemclick %}

                    {% if is_editable %}
                    if ({{ view_prefix }}fields_editable.includes(id.column)) {
                        this.editCell(id.row,id.column,false,true);
                    }
                    {% endif %}

                    {% for field in fields %}
                    {% if field.click_action %}
                    if ((id.column == '{{ field.field_name }}') || (id.column == '{{ field.column_name }}')) {
                        {{ field.click_action|safe }};
                    } else
                    {% endif %}
                    {% endfor %}
                    {% if is_enable_column_webgis %}
                    {% for layer in layers_columns %}
                    if ((id.column == 'cmd_gotomap_{{layer.codename}}')) {
                        if (String(el.{{ layer.geofieldname }}_available).toLowerCase() == "true") {
                            whenWebgisReady(function (map) {
                                map.goToWebgisPk('{{layer.qxsname}}', '{{ pk_field_name }}', el.{{column_id}});
                            });
                        }
                    } else
                    {% endfor %}
                    {% endif %}

                    if (id.column == 'cmd_cp') {
                        {% block cmd_cp_click %}
                            {% if has_add_permission and is_enable_column_copy %}
                                load_js('{{ url_create|safe }}{% if '?' in url_create %}&{% else %}?{% endif %}pk_copy=' + el.{{column_id}}, undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending=true);
                            {% endif %}
                        {% endblock %}
                    } else if (id.column == 'cmd_rm') {
                        {% block cmd_rm_click %}
                            {% if has_delete_permission and is_enable_column_delete %}
                                {% if column_delete_hidden_field %}
                                if (String(el.{{ column_delete_hidden_field }}).toLowerCase() == "true") return;
                                {% endif %}
                                let url_delete = '{{ url_delete|safe }}'.replace('0', el.{{column_id}});
                                function done_check_delete_permission(msg){
                                    if (msg['has_delete_permission']==true) {
                                        load_js(url_delete, undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending=true);
                                    } else {
                                        webix.confirm({
                                            title: msg['info_no_delete_permission'].join(', '),
                                            ok: "{{_("Continue")|escapejs}}",
                                            cancel: "{{_("Undo")|escapejs}}",
                                        }).then(function(result){
    //                                        $$('{{ webix_container_id }}').hideOverlay();
                                            load_js(url_delete, undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending=true);
                                        }).fail(function(result){
                                            $$('{{ webix_container_id }}').hideOverlay();

                                        })
                                    }
                                    }
                                load_js(url_delete+'{% if '?' in url_delete %}&{% else %}?{% endif %}json=true', undefined, undefined, undefined, undefined, undefined, 'json', abortAllPending=true, done_check_delete_permission);
                            {% endif %}
                        {% endblock %}
                    } else if (id.column!='checkbox_action') {
                        {% block update_click %}
                            {% if is_enable_row_click %}
                                {% if is_editable %}if (!{{ view_prefix }}fields_editable.includes(id.column)){{% endif %}
                                    {% if type_row_click == 'single' %}
                                    {% block update_url_call %}
                                    load_js('{{ url_update|safe }}'.replace('0', el.{{column_id}}), undefined, undefined, undefined, undefined, undefined, undefined, abortAllPending=true);
                                    {% endblock %}
                                    {% else %}
                                    webix.message({type: "success", text: "{{_("Double click to edit the element")|escapejs}}"});
                                    {% endif %}
                                {% if is_editable %} } {% endif %}
                            {% endif %}
                        {% endblock %}
                    }
                    {% endblock %}
                },

                {% endblock %}
            },
            {% block extra_datatable_options %}{% endblock %}
        }, 1);

        {# Toggle the row check on mousedown of the checkbox cell, bypassing the default Webix click handling. Webix waits a few hundred ms after each click to detect a double click, selects the row on mousedown, and redraws the row on every check: under fast consecutive clicks this chain dropped events. Acting on mousedown and calling preventDefault is immediate and reliable. #}
        (function () {
            var dt = $$('{{ view_prefix }}datatable');
            if (!dt || !dt.$view) return;
            webix.event(dt.$view, "mousedown", function (e) {
                var loc = dt.locate(e);
                if (!loc || loc.column !== "checkbox_action") return;
                var item = dt.getItem(loc.row);
                if (!item) return;
                {{ view_prefix }}_shift_pressed_on_checkbox = e.shiftKey === true;
                var new_state = !item.checkbox_action;
                {# Do as little as possible here. Any heavy Webix call (updateItem, refresh, fire-now onCheck) would block the next mousedown if the user is clicking quickly. The full update is scheduled below via webix.delay. #}
                item.checkbox_action = new_state;
                var input_node = (e.target && e.target.tagName === "INPUT") ? e.target : null;
                if (!input_node && e.target && e.target.closest) {
                    var cell_node = e.target.closest(".webix_cell");
                    if (cell_node) {
                        input_node = cell_node.querySelector("input[type='checkbox']");
                    }
                }
                if (input_node) input_node.checked = new_state;
                if (new_state) dt.addRowCss(loc.row, "selected");
                else dt.removeRowCss(loc.row, "selected");
                webix.delay(function () {
                    dt.callEvent("onCheck", [loc.row, "checkbox_action", new_state ? 1 : 0]);
                }, null, [], 0);
                if (e.preventDefault) e.preventDefault();
                if (e.stopPropagation) e.stopPropagation();
                return false;
            }, {capture: true});
            {# The click that follows the mousedown must not toggle the check again: the browser would flip the input and the Webix checkbox handler would read it back, unchecking the row. #}
            webix.event(dt.$view, "click", function (e) {
                var loc = dt.locate(e);
                if (!loc || loc.column !== "checkbox_action" || !loc.row) return;
                if (e.preventDefault) e.preventDefault();
                if (e.stopPropagation) e.stopPropagation();
                return false;
            }, {capture: true});
        })();

        {% block footer %}
            {% if is_enable_footer %}
                {% if not is_json_loading %}
                    {% for field_name, field_value in footer.items %}
                        $$('{{ view_prefix }}datatable').getColumnConfig('{{ field_name }}'.replace('_footer', '')).footer[0].text = "{{ field_value }}"
                    {% endfor %}
                    $$('{{ view_prefix }}datatable').refreshColumns();
                {% endif %}
            {% endif %}
        {% endblock %}

        {% endblock %}

        {% block toolbar_list %}
          {% if model %}
            {% include "django_webix/include/actions_utils.js" %}
            {% block toolbar_list_actions %}
              {% include "django_webix/include/actions_list.js" %}
            {% endblock %}
          {% endif %}
          {% include "django_webix/include/toolbar_list.js" %}
        {% endblock %}

 {%  if is_json_loading %}

        {# save for other purpose #}
        var {{ view_prefix }}initial_state = {{ view_prefix }}get_state_ui();
        {# on init set page=0 and scroll=0;0 if not caming from form/detail #}
        {% if 'full_state' not in request.GET %}
        {{ view_prefix }}set_preload_state();
        {% endif %}

        {% block pre_json_load %}
        {% endblock %}

        setTimeout(function() {
           {{ view_prefix }}_first_load = false;
           {{ view_prefix }}restore_state_grid();
           {{ view_prefix }}apply_filters(); // must always get first page
        },100) // build grid browser timing
        {% endif %}

        function {{ view_prefix }}enable_datatable_custom_ui() {
            {# early return when datatable/pager are missing (user navigated away before onAfterLoad fired) #}
            if (!$$("{{ view_prefix }}datatable") || !$$("{{ view_prefix }}datatable_pager")) {
                return;
            }
            {# init and remove pager and scroll #}
            {{ view_prefix }}save_state(area='init');
            {# onAfterLoad calls this after every page of data: the handlers are attached once, otherwise every page adds one more save to each scroll #}
            if ($$("{{ view_prefix }}datatable").save_state_attached) {
                return;
            }
            $$("{{ view_prefix }}datatable").save_state_attached = true;
            {# attach save state #}
            $$("{{ view_prefix }}datatable").attachEvent("onAfterScroll", function(id){
              {{ view_prefix }}save_state(area='scroll');
              });
            $$("{{ view_prefix }}datatable").attachEvent("onAfterSort", function(id){
                {{ view_prefix }}save_state(area='sort');
              });
            $$("{{ view_prefix }}datatable").attachEvent("onColumnResize", function(id){
              {{ view_prefix }}save_state(area='resize');
              });
            $$("{{ view_prefix }}datatable").attachEvent("onAfterColumnHide", function(id){
              {{ view_prefix }}save_state(area='hide');
              });
            $$("{{ view_prefix }}datatable").attachEvent("onAfterColumnShow", function(id){
              {{ view_prefix }}save_state(area='show');
              });
            $$("{{ view_prefix }}datatable_pager").attachEvent("onAfterPageChange", function(id){
              {{ view_prefix }}save_state(area='pager');
              });
        }

    {% endif %}

{% endif %}

{% block extrajs_post %}{% endblock %}
{% endblock %}
