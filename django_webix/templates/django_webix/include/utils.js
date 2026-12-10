{% load static django_webix_utils i18n cache filtersmerger_utils %}

{% get_request_filter_params %}
{% get_current_language as LANG %}
{% webix_version as VER %}

let isListenerPopstateAdded = false;

if (!isListenerPopstateAdded) {
    window.addEventListener('popstate', function(event) {
        const urlObj = new URL(window.location.href);
        const state = (event.state && event.state.lnk) || urlObj.searchParams.get('state');
        if (state && state !== 'null' && state !== 'undefined') {
            // load_js runs the answer as a script: only a page of this site, the state can come from a link
            if (new URL(state, window.location.href).origin !== window.location.origin) {
                console.warn('popstate: state outside this site, ignored', state);
                return;
            }
            console.debug('popstate: browser navigated back/forward, restoring state from URL', state);
            // abort pending xhr so stale .done() callbacks won't run on widgets that are about to be replaced
            load_js(state, undefined, undefined, undefined, undefined, undefined, undefined, true);
        } else {
            console.debug('popstate: no state in URL, ignoring (initial history entry)');
        }
    });
    isListenerPopstateAdded = true;
}

{# The messages (errors of a form, notices) open at the bottom right, above the buttons of the form (inlines.css): at the top they covered the commands of the title bar and the tabs under it #}
webix.message.position = "bottom";

{% cache None "dwx_html" VER %}
{% include "django_webix/include/utils/html.js" %}
{% endcache %}

webix.editors.datetime = webix.extend( {
	focus	:function(){},
	popupType:"datetime",
	setValue:function(value){
		this._is_string = this.config.stringResult || (value && typeof value == "string");
		webix.editors.popup.setValue.call(this, value);
	},
	getValue:function(){
		return this.getInputNode().getValue(this._is_string?webix.i18n.parseFormatStr:"")||"";
	},
	popupInit:function(popup){
		popup.getChildViews()[0].attachEvent("onDateSelect", function(value){
			callEvent("onEditEnd",[value]);
		});
	}
}, webix.editors.popup);

webix.editors.$popup.datetime = {
    height: 250,
    width: 250,
    padding: 0,
    view: "popup",
    body: {
        view: "calendar", timepicker: true, icons: true, borderless: true
    },
}

{# webix moves a lone end date onto the start: the date range filters keep {start: null, end: X} as "until X" #}
{# dates are parsed here and not with _string_to_date, which webix.min.js renames #}
function dateRangeFilterDate(date) {
  if (typeof date == "string") date = webix.i18n.parseFormatDate(date);
  return (!date || isNaN(date * 1)) ? null : date;
}

webix.protoUI({
  name: "dateRangeFilterPicker",
  $prepareValue: function (value) {
    var end = value ? dateRangeFilterDate(value.end) : null;
    if (end && !dateRangeFilterDate(value.start)) {
      return {start: null, end: end};
    }
    return webix.ui.daterangepicker.prototype.$prepareValue.apply(this, arguments);
  },
  {# webix writes a half range as " - X" or "X", which read as a broken range and as a single day #}
  $setValue: function (value) {
    webix.ui.daterangepicker.prototype.$setValue.apply(this, arguments);
    var start = value ? dateRangeFilterDate(value.start) : null;
    var end = value ? dateRangeFilterDate(value.end) : null;
    var input = this.getInputNode();
    if (!start === !end || !input) return;
    var text = (end ? "\u2264\u00a0" : "\u2265\u00a0") + webix.Date.dateToStr(this.config.format || webix.i18n.dateFormat)(end || start);
    this.config.text = text;
    input.innerHTML = webix.template.escape(text);
  },
  {# webix turns the stored dates into strings on getValue with stringResult: the next setValue saw a change, #}
  {# its onChange redrew the header and the header set the value again, until the stack overflowed #}
  getValue: function () {
    var value = this.config.value;
    if (!value) return webix.ui.daterangepicker.prototype.getValue.apply(this, arguments);
    this.config.value = webix.copy(value);
    var result = webix.ui.daterangepicker.prototype.getValue.apply(this, arguments);
    this.config.value = value;
    return result;
  }
}, webix.ui.daterangepicker);

webix.ui.datafilter.dateRangeFilter = webix.extend({
  inputtype: "dateRangeFilterPicker",
  prepare: function (value, config) {
    if (!value.start && !value.end) return "";
    return $$(config.richselect).$prepareValue(value);
  }
}, webix.ui.datafilter.dateRangeFilter)

{# the header can be redrawn before its pickers are attached: without a picker there is no value, as in webix #}
webix.ui.datafilter.serverDateRangeFilter = webix.extend({
  $server: true,
  getValue:function(t){
    var e=this.getInputNode(t);
    if (!e) return "";
    e.config.stringResult=true;
    return e.getValue()
  }
}, webix.ui.datafilter.dateRangeFilter)

{% include "django_webix/include/utils/filters.js" %}

{% cache None "dwx_csrf" VER %}
{% include "django_webix/include/utils/csrf.js" %}
{% endcache %}

{% cache 86400 "dwx_locale" LANG VER %}
{% include "django_webix/include/utils/locale.js" %}
{% endcache %}

{% cache 86400 "dwx_templates" LANG VER %}
{% include "django_webix/include/utils/templates.js" %}
{% endcache %}

{% cache 86400 "dwx_modal" LANG VER %}
{% include "django_webix/include/utils/modal.js" %}
{% endcache %}

{% include "django_webix/include/utils/ajax.js" %}

{% cache None "dwx_autocomplete" VER %}
{% include "django_webix/include/utils/autocomplete.js" %}
{% endcache %}

{% cache 86400 "dwx_webix_ext" LANG VER %}
{% include "django_webix/include/utils/webix_extensions.js" %}
{% endcache %}
