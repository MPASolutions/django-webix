{% load i18n django_webix_utils %}

{% if importer and not importer.valid %}
/**
 * Order of the problems of the import: the problems of the whole file first, then the rows in their order
 */
function import_validation_order(a, b) {
  return (isNaN(parseInt(a.pos)) ? -1 : parseInt(a.pos)) - (isNaN(parseInt(b.pos)) ? -1 : parseInt(b.pos));
}

{% blocktrans count counter=importer.nerrors asvar errors_count %}{{ counter }} error{% plural %}{{ counter }} errors{% endblocktrans %}
{% blocktrans with number="__number__" asvar row_label %}Row {{ number }}{% endblocktrans %}
{% blocktrans count counter=importer.nwarnings asvar warnings_count %}{{ counter }} warning{% plural %}{{ counter }} warnings{% endblocktrans %}
webix.ui({
  id: 'err_pop',
  view: "window",
  {# on the page: on a 1280x720 screen the browser leaves about 600 pixels #}
  width: 700, height: Math.min(700, Math.round(window.innerHeight * 0.9)),
  modal: true,
  move: true,
  resize: true,
  css: ".webix_alert-error",
  position: "center",
  head: {
    rows: [
      {
        view: "toolbar",
        cols: [
          {
            view: "label",
            css: {'font-weight': 'bold'},
            label: "{{_('Attachment')|escapejs}}: &nbsp; {{ errors_count|escapejs }} &nbsp; {{_('and')|escapejs }} &nbsp; {{ warnings_count|escapejs }}"
          }, //5c5c5c background
          /*{
            view: "button",
            type: 'iconButton',
            width: 27,
            icon: 'fas fa-times',
            align: 'right',
            click: "$$('err_pop').close();"
          },*/
        ]
      },
      {
        view: "label",
        css: {"background": "#8B0000 !important", 'color': '#ccc !important', 'font-weight': 'bold'},
        label: "&nbsp;&nbsp;{{ importer.meta.filename|escape_webix|escapejs }} ({{_("sheet")|escapejs}} {{ importer.meta.sheet|escape_webix|escapejs }})"
      },
    ],
  },
  body: {
    rows: [
      {% if importer.nerrors > 0 %}
      {
        view: "toolbar",
        // css: "highlighted_header header2",
        paddingX: 5,
        paddingY: 5,
        height: 40,
        cols: [
          {
            "template": "<span class='webix_icon fas fa-exclamation-circle'></span><b> {{_("Errors")|escapejs}} </b>",
            "css": "sub_title2",
            borderless: true
          }
        ]
      },
      {
        view: "unitlist",
        id: "list",
        select: true,
        padding: 40,
        ready: function () {
          this.sort(import_validation_order);
        },
        uniteBy: function (obj) {
          //check if pos is not valid integer
          if (isNaN(parseInt(obj.pos))) { // now only obj.pos==='GENERALE'
            return obj.pos;
          } else {
            return "{{ row_label|escapejs }}".replace("__number__", obj.pos);
          }
        },
        //template: "<b>#field#:</b> #mess#",
        template: function (obj) {
          if (isNaN(parseInt(obj.pos))) { // now only obj.pos==='GENERALE'
            return '<b>' + obj.field + '</b>: ' + obj.mess;
          } else if (obj.field === 'OTHER') {
            return '<b>{{_("Global controls")|escapejs}}</b>: ' + obj.mess;
          } else if (obj.value) {
            return '{{_("Column")|escapejs}} <b>' + obj.field + '</b> [' + obj.value + ']: ' + obj.mess;
          } else {
            return '{{_("Column")|escapejs}} <b>' + obj.field + '</b>: ' + obj.mess;
          }
        },
        type: {
          height: "auto"
        },
        data: [
          {% for el in importer.errors %}
          {
            pos: '{{ el.pos|escape_webix|escapejs }}',
            field: '{{ el.field|escape_webix|escapejs }}',
            value: '{{ el.value|escape_webix|escapejs }}',
            mess: '{{ el.mess|escape_webix|escapejs }}'
          },
          {% endfor %}
        ]
      },
      {% endif %}

      {% if importer.nwarnings > 0 %}
      {
        view: "toolbar",
        // css: "highlighted_header header2",
        paddingX: 5,
        paddingY: 5,
        height: 40,
        cols: [
          {
            "template": "<span class='webix_icon fas fa-exclamation'></span><b> {{_("Warnings")|escapejs}} </b>",
            "css": "sub_title2",
            borderless: true
          }
        ]
      },
      {
        view: "unitlist",
        id: "list",
        select: true,
        padding: 40,
        ready: function () {
          this.sort(import_validation_order);
        },
        uniteBy: function (obj) {
          //check if pos is not valid integer
          if (isNaN(parseInt(obj.pos))) { // now only obj.pos==='GENERALE'
            return obj.pos;
          } else {
            return "{{ row_label|escapejs }}".replace("__number__", obj.pos);
          }
        },
        //template: "<b>#field#:</b> #mess#",
        template: function (obj) {
          if (isNaN(parseInt(obj.pos))) { // now only obj.pos==='GENERALE'
            return '<b>' + obj.field + '</b>: ' + obj.mess;
          } else if (obj.field === 'OTHER') {
            return '<b>{{_("Global controls")|escapejs}}</b>: ' + obj.mess;
          } else if (obj.value) {
            return '{{_("Column")|escapejs}} <b>' + obj.field + '</b> [' + obj.value + ']: ' + obj.mess;
          } else {
            return '{{_("Column")|escapejs}} <b>' + obj.field + '</b>: ' + obj.mess;
          }
        },
        type: {
          height: "auto"
        },
        data: [
          {% for el in importer.warnings %}
          {
            pos: '{{ el.pos|escape_webix|escapejs }}',
            field: '{{ el.field|escape_webix|escapejs }}',
            value: '{{ el.value|escape_webix|escapejs }}',
            mess: '{{ el.mess|escape_webix|escapejs }}'
          },
          {% endfor %}
        ]
      },
      {% endif %}

      {
        view: "toolbar",
        margin: 5,
        id: "toolbar_confirm_validation",
        cols: [
          {
            view: "button",
            align: "left",
            icon: "eraser",
            id: 'close',
            label: "{{_("Close and correct")|escapejs}}",
            on: {
              'onItemClick': function (id) {
                if ($$('err_pop')) $$('err_pop').close();
              }
            }
          },
          {},
          /*
          {% if importer.nwarnings > 0 and  importer.nerrors == 0%}
          {
            view: "button",
            align: "left",
            icon: "eraser",
            id: 'continue',
            label: "{{_("Continue with warnings")|escapejs}}",
          }
          {% else %}
          {},
          {% endif %}
          */
        ]
      }
    ]
  }
}).show();
{% endif %}
