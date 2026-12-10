{% load i18n %}

        $$("{{ webix_container_id }}").addView({
            cols:[

                {
                 {% if request.user_agent.is_mobile %}hidden: true,{% endif %}
                 width:360,
                 cols:[
                    {
                        id: '{{ view_prefix }}select_all_button',
                        view: 'button',
                        css:'webix_danger',
                        value: '{{ _("Select all")|escapejs }}',
                        width:120,
                        hidden: true,
                        click: function (id, event) {
                            $$('{{ view_prefix }}select_all_checkbox').setValue(1);
                            {{ view_prefix }}update_counter();
                        }
                    },
                    {
                        id: '{{ view_prefix }}unselect_all_button',
                        view: 'button',
                        value: '{{ _("Cancel selection")|escapejs }}',
                        width:120,
                        hidden: true,
                        click: function (id, event) {
                            $$('{{ view_prefix }}select_all_checkbox').setValue(0);
                            $$('{{ view_prefix }}datatable').getHeaderContent("id_{{ view_prefix }}master_checkbox").uncheck();
                            {{ view_prefix }}update_counter();
                        }
                    },
                    {id: '{{ view_prefix }}select_all_checkbox', view: 'checkbox', value: 0, hidden:true},
                    {id: '{{ view_prefix }}stats_list', view: 'label', label: '',width:230},
                    ]
                },

                {
                    cols:[
                        {
                            {% if request.user_agent.is_mobile %}hidden: true,{% endif %}
                        },
                        {%  if is_json_loading %}
                        {
                            template: "{common.first()} {common.prev()} {common.pages()} {common.next()} {common.last()}",
                            id: "{{ view_prefix }}datatable_pager", // the container to place the pager controls into
                            view: "pager",
                            hidden: true,
                            {% if not request.user_agent.is_mobile %}minWidth: 460,{% endif %}
                            group: 4, // buttons for next and back
                            css: {'text-align':'center'},
                            // must to be the same of url request because managed from interface
                            size: {{ paginate_count_default }},
                            page: {{ view_prefix }}initial_page,
                            on: {
                                onBeforePageChange: function (new_page, old_page) {
                                    {% comment %}
                                    On page change clear only the visual state of the master checkbox.
                                    Calling the built-in header.uncheck() would also untick every record loaded
                                    in memory (including rows from previously visited pages), wiping selection
                                    the user expects to keep. Also reset the shift+click anchor.
                                    {% endcomment %}
                                    var dt = $$('{{ view_prefix }}datatable');
                                    var master_content_id = "id_{{ view_prefix }}master_checkbox";
                                    var header = dt && dt.getHeaderContent(master_content_id);
                                    if (header != undefined && header.isChecked && header.isChecked() == true) {
                                        var dfilter = webix.ui.datafilter.pageMasterCheckbox;
                                        if (dfilter && typeof dfilter.pageMasterVisual === "function") {
                                            dfilter.pageMasterVisual(dt, master_content_id, false);
                                        }
                                    }
                                    if (typeof {{ view_prefix }}_last_checked_row !== "undefined") {
                                        {{ view_prefix }}_last_checked_row = null;
                                    }
                                }
                            }
                        },
                        {% endif %}
                        {
                            {% if request.user_agent.is_mobile %}hidden: true,{% endif %}
                        }
                    ]
                },

                {
                    {# balances the counter on the left only when there is room, so the pager never widens the list #}
                    maxWidth:360,
                    {% if request.user_agent.is_mobile %}hidden: true,{% endif %}
                    $template: "Spacer"
                },
            {%  if is_json_loading %}
                {
                    id: '{{ view_prefix }}datatable_pager_goto',
                    cols:[
                        {
                            view:"text",
                            name:"goto_page",
                            id:"goto_page",
                            width:70,
                            pattern:{ mask:'#'.repeat(Math.pow(2,10)), allow:/[0-9]/g}
                        },
                        {
                            view:"button",
                            {# own context: the "Go" of django.contrib.admin, often installed first, is too long here #}
                            value:"{% translate "Go" context "go to page" as label_go %}{{ label_go|escapejs }}",
                            width:40,
                            align:"right",
                            on: {
                                onItemClick: function (id, e, node){
                                    $$('{{ view_prefix }}datatable').setPage($$('goto_page').getValue()-1);
                                }
                            }
                        },
                    ]
                }
            {% endif %}

            ]
        })
