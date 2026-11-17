{% comment %}
Values of the database reach the cells of the lists and the options of the dropdowns as text, never as HTML.

Webix writes the value of a datatable column without template, and the text of every option of richselect, combo,
multicombo, multiselect, select and of the "select" list editor, with innerHTML: a value like
<img src=x onerror=...> ran in the session of whoever opened the list or the dropdown.

- Cells: escape_datatable_columns gives the columns without template of the package lists a template that escapes the
  value (or the text of its option). The data stay the real values: filters, sort, list editing and export read them.
  A column with its own template, or with html: true, keeps its HTML under the control of who wrote it.
- Options: the list of a suggest with a list body shows its options with webix_escape_text. A suggest with its own
  body template, or with another body (tree, colorboard, dataview, datatable), keeps the template of that view.
  The text that goes into an input (combo, combo editor) is read back from that HTML as text.
- select view and select editor build their <option> with escaped text and value.

Texts written in a Django template with {{ x }} arrive already escaped: webix_escape_text decodes their entities
before escaping, so they read as before ("dell'esca", not "dell&#x27;esca") and only tags become text.

The private names of webix are mangled in webix.min.js: only public names and the defaults of the views are used.
call(-1) resolves a lazily defined view class without creating an instance.
{% endcomment %}

/**
 * Text of an HTML string, for an input value: tags dropped and entities decoded.
 * DOMParser builds an inert document: nothing in it is loaded or run.
 */
function webix_html_to_text(html) {
    if (html === undefined || html === null || html === "")
        return "";
    return new DOMParser().parseFromString(String(html), "text/html").documentElement.textContent;
}

/**
 * Entities of a text decoded, tags kept as text: a textarea parses its content as text, nothing is created or run.
 */
function webix_decode_entities(text) {
    var textarea = document.createElement("textarea");
    textarea.innerHTML = String(text);
    return textarea.value;
}

/**
 * Text for HTML: its entities decoded, as webix showed them, then escaped.
 */
function webix_escape_text(value) {
    if (value === undefined || value === null)
        return "";
    return webix.template.escape(webix_decode_entities(value));
}

/**
 * Template of the options of a list: the text as text.
 */
function webix_option_template(obj) {
    return webix_escape_text(obj.value);
}

/**
 * Cell template of a column without its own template: the value, or the text of its option, as text.
 * It does what webix does by default (format before, option text of a column with options) and escapes the result.
 */
function escape_datatable_cell(obj, common, value, column) {
    if (column.collection) {
        var separator = typeof column.optionslist === "string" ? column.optionslist : ",";
        var ids = column.optionslist ? (value ? value.toString().split(separator) : []) : [value];
        value = ids.map(function (id) {
            var option = column.collection.getItem(id);
            return option && (option.value || option.value === 0) ? option.value : "";
        }).join(", ");
    }
    return webix_escape_text(value);
}

/**
 * Columns of a datatable with the values shown as text: a column without template gets escape_datatable_cell.
 * A column with its own template, or with html: true (its values are HTML on purpose), is left as it is.
 */
function escape_datatable_columns(columns) {
    for (var i = 0; i < columns.length; i++) {
        if (columns[i] && !columns[i].html && !columns[i].template)
            columns[i].template = escape_datatable_cell;
    }
    return columns;
}

(function () {
    if (webix.ui.select.escapeValues)
        return;
    webix.ui.select.escapeValues = true;

    function resolve(view) {
        return view.prototype.defaults ? view : view.call(-1);
    }

    {# the option list of a suggest: only a list body, the defaults of the body are shared with tree, colorboard, #}
    {# dataview and datatable suggests and would replace their templates #}
    var suggest = resolve(webix.ui.suggest);
    var suggest_init = suggest.prototype.$init;
    suggest.prototype.$init = function (config) {
        if (!config)
            return suggest_init.apply(this, arguments);
        var body = config.body || {};
        if ((body.view || config.type || this.defaults.type) === "list" && !body.template && !config.template)
            config.body = webix.extend({template: webix_option_template}, body);
        return suggest_init.apply(this, arguments);
    };
    var multisuggest = resolve(webix.ui.multisuggest);
    var checksuggest = resolve(webix.ui.checksuggest);
    [multisuggest, checksuggest].forEach(function (view) {
        view.prototype.defaults.body.rows.forEach(function (row) {
            if (row.view === "list")
                row.template = webix_option_template;
        });
        {# their filter compares the typed text with the option text, which is now HTML #}
        view.prototype.defaults.filter = function (item, value) {
            var text = webix_html_to_text(this.getItemText(item.id));
            return text.toLowerCase().indexOf(value.toLowerCase()) > -1;
        };
    });

    {# combo writes the option text in an input without its tags: the entities of the escape are decoded and the #}
    {# tags dropped as webix does, so getText() gives what it gave before (projects put it in confirm messages) #}
    var combo = resolve(webix.ui.combo);
    var combo_set_value = combo.prototype.$setValue;
    combo.prototype.$setValue = function () {
        var result = combo_set_value.apply(this, arguments);
        var input = this.getInputNode();
        if (input && input.value !== undefined && this.config.text) {
            this.config.text = webix_html_to_text(this.config.text).replace(/<[^>]*>/g, "");
            input.value = this.config.text;
        }
        return result;
    };

    {# a suggest linked to a plain input (no master view) writes the option text in it #}
    var set_master_value = suggest.prototype.setMasterValue;
    suggest.prototype.setMasterValue = function () {
        if (this.config.master)
            return set_master_value.apply(this, arguments);
        var get_item_text = this.getItemText;
        this.getItemText = function (id) {
            return webix_html_to_text(get_item_text.call(this, id));
        };
        try {
            return set_master_value.apply(this, arguments);
        } finally {
            delete this.getItemText;
        }
    };

    var combo_editor_set_value = webix.editors.combo.setValue;
    webix.editors.combo.setValue = function () {
        combo_editor_set_value.apply(this, arguments);
        var input = this.getInputNode(this.node);
        input.value = webix_html_to_text(input.value);
    };

    /**
     * Options as webix reads them ("a" or {id, value}) with id and value escaped for HTML.
     */
    function escape_options(options) {
        return options.map(function (option) {
            if (typeof option !== "object")
                option = {id: option, value: option};
            var id = option.id === undefined ? option.value : option.id;
            var value = option.value === undefined ? option.id : option.value;
            return {id: webix_escape_text(id), value: webix_escape_text(value)};
        });
    }

    var select = resolve(webix.ui.select);
    var select_template = select.prototype.defaults.template;
    select.prototype.defaults.template = function (obj, common) {
        if (!webix.isArray(obj.options))
            return select_template.apply(this, arguments);
        var config = webix.extend({}, obj);
        config.options = escape_options(obj.options);
        config.value = webix_escape_text(obj.value);
        return select_template.call(this, config, common);
    };

    {# the list editor "select" writes the options as HTML: built here with the DOM, as text #}
    webix.editors.select.render = function () {
        var options = this.config.options || this.config.collection;
        var select_node = document.createElement("select");
        var header = this.config.header && this.config.header[0] ? this.config.header[0].text : this.config.label;
        select_node.setAttribute("aria-label", webix_html_to_text(header));

        function add(id, value) {
            var option = document.createElement("option");
            option.value = webix_decode_entities(id);
            option.text = webix_decode_entities(value);
            select_node.add(option);
        }

        if (options && options.data && options.data.each) {
            options.data.each(function (option) {
                add(option.id, option.value);
            });
        } else if (webix.isArray(options)) {
            options.forEach(function (option) {
                if (typeof option !== "object")
                    add(option, option);
                else
                    add(option.id === undefined ? option.value : option.id, option.value);
            });
        } else {
            for (var key in options)
                add(key, options[key]);
        }
        var node = document.createElement("div");
        node.className = "webix_dt_editor";
        node.appendChild(select_node);
        return node;
    };
})();
