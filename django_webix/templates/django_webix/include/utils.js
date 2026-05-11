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
            console.debug('popstate: browser navigated back/forward, restoring state from URL', state);
            // abort pending xhr so stale .done() callbacks won't run on widgets that are about to be replaced
            load_js(state, undefined, undefined, undefined, undefined, undefined, undefined, true);
        } else {
            console.debug('popstate: no state in URL, ignoring (initial history entry)');
        }
    });
    isListenerPopstateAdded = true;
}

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

webix.ui.datafilter.serverDateRangeFilter = webix.extend({
  getValue:function(t){
    var e=this.getInputNode(t);
    e.config.stringResult=true;
    return e.getValue()
  }
}, webix.ui.datafilter.serverDateRangeFilter)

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
