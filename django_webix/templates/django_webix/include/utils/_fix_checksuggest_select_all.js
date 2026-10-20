{% comment %}
Webix bug (11.2.0, still in 11.4.1): "select all" in a checksuggest whose list is empty
(e.g. the typed text matches no option) reads the DOM node of the first list item and
throws "Cannot read properties of undefined (reading 'getElementsByTagName')".
The private method that fails has a mangled name in webix.min.js, so the public handler
of the "select all" checkbox is wrapped instead: with nothing to select it does nothing.
call(-1) resolves the lazily defined checksuggest class without creating an instance.
The flag keeps the wrapper single when this file is included more than once.
{% endcomment %}
(function () {
    var checksuggest = webix.ui.checksuggest.prototype.defaults ? webix.ui.checksuggest : webix.ui.checksuggest.call(-1);
    var on = checksuggest.prototype.defaults.body.rows[0].on;
    if (on.onItemClick.emptyListGuard)
        return;
    var onItemClick = on.onItemClick;
    on.onItemClick = function () {
        if (!this.getParentView().getParentView().getList().count())
            return;
        return onItemClick.apply(this, arguments);
    };
    on.onItemClick.emptyListGuard = true;
})();
