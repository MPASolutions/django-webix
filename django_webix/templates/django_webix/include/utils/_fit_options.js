{% comment %}
fitOptions: a richselect, combo or select as wide as its longest option.

The width the field needs is the room of the longest text it can show (options, placeholder, a label on top),
measured in the browser in the style of the field and in the language of the page, plus what the field takes around
the text (label, paddings, borders, arrow) and a small margin. That part is read from the field as it is drawn (its
width minus the room left to the text), so labels on the left, skins and icons count without constants, except the
arrow of a native select, drawn by the browser.

The field does not set its width: it gives that need to the layout as its maxWidth and keeps its gravity. In a row
with other views it shares the row as before, up to its need. To give it all the room it needs, the spacer next to it
has a small gravity ({gravity: 0.001}): the field takes what it needs and the spacer the rest. A row narrower than the
need narrows the field with it. maxWidth counts only among columns: in a layout of rows (the fields of a form one
under the other) Webix gives every field the whole width, with or without fitOptions.

- Off by default: a field without fitOptions keeps the width the layout gives it.
- Only richselect, combo and select: multicombo and multiselect, which inherit from them, keep their width.
- A width or an inputWidth given to the field wins: fitOptions does nothing.
- The rows of a tabular inline keep the width of their column: fitOptions does nothing there.
- minWidth and maxWidth of the field bound the need (a minWidth defined after the draw counts from the next fit).
  When the field is narrower than the need the text is cut and the chosen option is whole in the tooltip of the field.
- The width follows the options loaded later (parse, url, define("options")). A list that searches on the server
  while the user types (dataFeed: the autocomplete of the package) is measured on its placeholder and first options
  only. A field with no text to measure keeps its width. The text is measured, not the HTML around it: an icon in
  the template of the options or in a label on top needs a minWidth.
- A resize redraws the views of the row: the field does not resize while the focus is on it or on a box of its row
  where the user types, so what is being typed is kept. It fits when the focus leaves them (the DOM focusout, which
  comes also for a click outside webix or in a frame), after the end of the press that moved the focus, however
  long, or a moment after the keyboard moved it. Any other view the resize redraws while it has the focus (a column
  next to the row, a button) gets it back, with the caret.
- No field resizes while a popup is open (the list of a combo, a calendar): a control would move away from the list
  it opened. The fields fit when it closes. A popup or a sidemenu that holds the waiting fields does not stop them.
- A field drawn hidden (a tab not shown) fits when it is shown, and every field fits again when the fonts of the
  page finish loading.
- The fields waiting to fit are measured together, then the layout is arranged once.
- A field changes its need only when what it must show changes: a resize that gives the text no more room is not
  repeated.
- The maxWidth the project gave is kept apart from the one fitOptions writes, also when the project defines it after
  the draw (a maxWidth equal to the one written is not told apart): a config copied from a drawn field (the rows
  copied as JSON) starts again from the bound of the project.

The private names of webix are mangled in webix.min.js: only public methods, events and config are used.
call(-1) resolves a lazily defined view class without creating an instance.
{% endcomment %}

(function () {
    if (webix.ui.select.fitOptions)
        return;
    webix.ui.select.fitOptions = true;

    var NAMES = ["richselect", "combo", "select"];
    {# the native arrow of a select is not in its paddings: the room the browser gives it #}
    var SELECT_ARROW = 24;
    {# room left after the longest text, so it does not touch the arrow; it also covers the rounding of the layout #}
    var MARGIN = 8;
    {# the style of a text, copied property by property: the font shorthand is empty when a font feature is set #}
    var TEXT_STYLE = [
        "fontFamily", "fontSize", "fontStyle", "fontWeight", "fontStretch", "fontSizeAdjust", "fontKerning",
        "fontVariantCaps", "fontVariantLigatures", "fontVariantNumeric", "fontVariantEastAsian", "fontFeatureSettings",
        "fontVariationSettings", "fontOpticalSizing", "letterSpacing", "wordSpacing", "textTransform", "textRendering"
    ];
    {# a blur from the keyboard waits this long before the field resizes #}
    var KEYBOARD_WAIT = 500;

    function resolve(view) {
        return view.prototype.defaults ? view : view.call(-1);
    }

    {# a text as the user reads it: only texts with entities or tags need the parser #}
    function plain(text) {
        text = text === undefined || text === null ? "" : String(text);
        return /[&<]/.test(text) ? webix_html_to_text(text) : text;
    }

    {# widths in pixels of the widest text of each group, as the page draws them in the style of the node of the #}
    {# group: one hidden span per text, all measured after a single layout #}
    function widest_all(groups) {
        var box = document.createElement("div");
        box.style.cssText = "position: absolute; left: -10000px; top: 0; visibility: hidden; white-space: pre;";
        var blocks = groups.map(function (group) {
            var style = window.getComputedStyle(group.node);
            var block = document.createElement("div");
            TEXT_STYLE.forEach(function (name) {
                if (style[name] !== undefined)
                    block.style[name] = style[name];
            });
            group.texts.forEach(function (text) {
                var span = document.createElement("span");
                span.style.display = "block";
                span.style.width = "max-content";
                span.textContent = text;
                block.appendChild(span);
            });
            box.appendChild(block);
            return block;
        });
        document.body.appendChild(box);
        var widths = blocks.map(function (block) {
            var width = 0;
            Array.prototype.forEach.call(block.childNodes, function (span) {
                width = Math.max(width, Math.ceil(span.getBoundingClientRect().width));
            });
            return width;
        });
        document.body.removeChild(box);
        return widths;
    }

    {# room for the text inside a node: its inner width without the paddings #}
    function room_of(node) {
        var style = window.getComputedStyle(node);
        return node.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    }

    {# the node that shows the chosen text: the static box of richselect, the input of combo, the select #}
    function text_node(view) {
        if (view.name === "richselect")
            return view.$view.querySelector(".webix_inp_static");
        if (view.name === "select")
            return view.$view.querySelector("select");
        return view.getInputNode();
    }

    function suggest_of(view) {
        return view.config.suggest ? $$(view.config.suggest) : null;
    }

    {# texts the field can show: its options and its placeholder #}
    function texts_of(view) {
        var texts = view.config.placeholder ? [plain(view.config.placeholder)] : [];
        if (view.name === "select") {
            Array.prototype.forEach.call(view.$view.querySelectorAll("option"), function (option) {
                texts.push(option.text);
            });
            return texts;
        }
        var suggest = suggest_of(view);
        if (suggest)
            suggest.getList().data.each(function (item) {
                texts.push(plain(suggest.getItemText(item.id)));
            }, null, true);
        return texts;
    }

    {# the text of the chosen option, for the tooltip #}
    function chosen_text(view) {
        if (view.name !== "select")
            return plain(view.getText());
        var node = text_node(view);
        return node && node.selectedIndex >= 0 ? node.options[node.selectedIndex].text : "";
    }

    {# the rows of a tabular inline sit in a container marked by tabular.js: their headings lay them out #}
    function in_tabular_row(view) {
        for (var parent = view.getParentView(); parent; parent = parent.getParentView()) {
            if (parent.config.dw_tabular)
                return true;
        }
        return false;
    }

    {# what a field must measure, or null when it cannot fit now #}
    function prepare(view) {
        if (!view.$view || !view.isVisible())
            return null;
        if (view._fitOptionsTabular === undefined)
            view._fitOptionsTabular = in_tabular_row(view);
        if (view._fitOptionsTabular)
            return null;
        var node = text_node(view);
        if (!node || !node.clientWidth)
            return null;
        var row = (view.getParentView() || view).$view;
        if (keeps_focus(view, row, document.activeElement)) {
            wait_for_focus(view, row);
            return null;
        }
        var texts = texts_of(view);
        if (!texts.length)
            return null;
        var config = view.config;
        var room = room_of(node);
        if (view.name === "select")
            room -= SELECT_ARROW;
        var label = config.labelPosition === "top" && config.label ? view.$view.querySelector("label") : null;
        var job = {view: view, node: node, texts: texts, extra: view.$width - room};
        if (label && label.clientWidth)
            job.label = {node: label, texts: [plain(config.label)], extra: view.$width - room_of(label)};
        return job;
    }

    {# the need of a measured field, the define of its maxWidth; true when the layout must be arranged #}
    function apply(job, longest, label_longest) {
        var view = job.view;
        var config = view.config;
        var need = job.extra + longest + MARGIN;
        if (job.label)
            need = Math.max(need, job.label.extra + label_longest + MARGIN);
        {# a maxWidth defined by the project before the first fit or after the last one is its new bound #}
        if (config.fitOptionsWritten === undefined || config.maxWidth !== config.fitOptionsWritten)
            view._fitOptionsMax = config.maxWidth;
        {# the whole text needs this much: narrower, the tooltip shows it #}
        view._fitOptionsWhole = need;
        if (view._fitOptionsMax)
            need = Math.min(need, view._fitOptionsMax);
        if (config.minWidth)
            need = Math.max(need, config.minWidth);
        {# the same texts already gave this field its need: another resize would not give them more room #}
        var key = longest + "|" + need;
        if (view._fitOptionsKey === key)
            return false;
        view._fitOptionsKey = key;
        {# fitOptionsWritten tells a later copy of this config that maxWidth was written here #}
        view.define({maxWidth: need, fitOptionsWritten: need, fitOptionsProjectMax: view._fitOptionsMax});
        return true;
    }

    {# the fields waiting to fit: measured together, then each layout that holds a changed field arranged once #}
    var waiting = [];
    var timer = null;

    {# the popup that holds every waiting field (a popup or a sidemenu with a form) does not stop them #}
    function holds_waiting(popup) {
        return waiting.length > 0 && waiting.every(function (view) {
            return view.$view && popup.$view.contains(view.$view);
        });
    }

    {# a popup on the page (the list of a combo, a calendar) is drawn on its control: a resize would move the #}
    {# control away from it #}
    function open_popup() {
        var nodes = document.querySelectorAll(".webix_popup[view_id]");
        for (var i = 0; i < nodes.length; i++) {
            var popup = $$(nodes[i].getAttribute("view_id"));
            if (popup && popup.isVisible() && !holds_waiting(popup))
                return popup;
        }
        return null;
    }

    {# a resize redraws the views it changes: the view that had the focus gets it back, with the caret #}
    function resize_keeping_focus(layouts) {
        var focused = document.activeElement;
        var owner = focused && focused !== document.body ? $$(focused) : null;
        var selection = focused && typeof focused.selectionStart === "number" ?
            [focused.selectionStart, focused.selectionEnd] : null;
        layouts.forEach(function (layout) {
            layout.resize();
        });
        if (!owner || !owner.$view || document.activeElement === focused || !owner.focus)
            return;
        owner.focus();
        {# the focus of some views (the handle of a slider) is not the node their focus() chooses: the redrawn #}
        {# node of the same class takes it #}
        var name = focused.classList && focused.classList[0];
        var same = name ? owner.$view.querySelector("." + name) : null;
        if (!owner.$view.contains(document.activeElement) && same && same.focus)
            same.focus();
        var node = document.activeElement;
        if (selection && node && typeof node.selectionStart === "number")
            node.setSelectionRange(selection[0], selection[1]);
    }

    function after_popups(callback) {
        var popup = open_popup();
        if (!popup)
            return callback();
        var events = [];
        var next = function () {
            if (!events.length)
                return;
            events.forEach(function (id) {
                popup.detachEvent(id);
            });
            events = [];
            after_popups(callback);
        };
        events.push(popup.attachEvent("onHide", next), popup.attachEvent("onDestruct", next));
    }

    function fit_waiting() {
        if (open_popup())
            return after_popups(fit_waiting);
        timer = null;
        var views = waiting;
        waiting = [];
        var jobs = [];
        views.forEach(function (view) {
            view._fitOptionsWaiting = false;
            var job = prepare(view);
            if (job)
                jobs.push(job);
        });
        if (!jobs.length)
            return;
        var groups = [];
        jobs.forEach(function (job) {
            groups.push(job);
            if (job.label)
                groups.push(job.label);
        });
        var widths = widest_all(groups);
        var layouts = [];
        var index = 0;
        jobs.forEach(function (job) {
            var longest = widths[index++];
            var label_longest = job.label ? widths[index++] : 0;
            var layout = job.view.getParentView() || job.view;
            if (apply(job, longest, label_longest) && layouts.indexOf(layout) < 0)
                layouts.push(layout);
        });
        resize_keeping_focus(layouts);
        jobs.forEach(function (job) {
            set_title(job.view);
        });
    }

    function fit_later(view) {
        follow_list(view);
        if (view._fitOptionsWaiting)
            return;
        view._fitOptionsWaiting = true;
        waiting.push(view);
        if (!timer)
            timer = webix.delay(fit_waiting);
    }

    {# narrower than its need the field cuts the chosen option: its whole text is the tooltip of the field #}
    function set_title(view) {
        var node = view.$view ? text_node(view) : null;
        if (!node)
            return;
        var cut = !!view._fitOptionsWhole && view.$width + 1 < view._fitOptionsWhole;
        node.title = cut ? chosen_text(view) : "";
    }

    {# the list of the options exists only after the init: its changes are followed from the first draw. A list #}
    {# that searches on the server changes while the user types: its later options are not followed #}
    function follow_list(view) {
        if (view._fitOptionsList)
            return;
        var suggest = suggest_of(view);
        if (!suggest)
            return;
        var list = suggest.getList();
        view._fitOptionsList = true;
        list.data.attachEvent("onStoreUpdated", function () {
            if (!list.config.dataFeed)
                fit_later(view);
        });
    }

    {# a press in progress: the blur it causes waits for its end, however long. The window sees the press first and #}
    {# its end even when a control stops it #}
    var pressed = false;
    var released = [];
    window.addEventListener("pointerdown", function () {
        pressed = true;
    }, true);
    ["pointerup", "pointercancel"].forEach(function (name) {
        window.addEventListener(name, function () {
            pressed = false;
            var callbacks = released;
            released = [];
            {# after the click the release causes, so the control under the pointer gets it before any resize #}
            setTimeout(function () {
                callbacks.forEach(function (callback) {
                    callback();
                });
            }, 0);
        }, true);
    });

    function after_press(callback) {
        if (pressed)
            released.push(callback);
        else
            callback();
    }

    {# after the focus leaves the row the field resizes once the press that moved it is over, or after a moment for #}
    {# the keyboard; a press begun in that moment (the control next to the field) is waited for too #}
    function after_gesture(callback) {
        if (pressed)
            after_press(callback);
        else
            setTimeout(function () {
                after_press(callback);
            }, KEYBOARD_WAIT);
    }

    {# the resize redraws the views of the row: the field with the focus, or a box of the row the user types in, #}
    {# would lose what is being typed; a button or a list next to the field gets its focus back after the resize #}
    function keeps_focus(view, row, node) {
        if (!node || !row.contains(node))
            return false;
        if (view.$view.contains(node))
            return true;
        return node.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].indexOf(node.tagName) >= 0;
    }

    function stop_waiting_focus(view) {
        var out = view._fitOptionsOut;
        if (!out)
            return;
        out.node.removeEventListener("focusout", out.listener);
        view._fitOptionsOut = null;
    }

    {# the DOM focusout of the row, not the onBlur of webix: it comes also for a click outside webix or in a frame #}
    function wait_for_focus(view, row) {
        if (view._fitOptionsOut && view._fitOptionsOut.node === row)
            return;
        stop_waiting_focus(view);
        var listener = function (event) {
            if (keeps_focus(view, row, event.relatedTarget))
                return;
            stop_waiting_focus(view);
            after_gesture(function () {
                if (view.$view)
                    fit_later(view);
            });
        };
        row.addEventListener("focusout", listener);
        view._fitOptionsOut = {node: row, listener: listener};
    }

    {# a font still loading measures with the fallback font: the fields fit again when the fonts are loaded #}
    var fitted = [];
    if (document.fonts)
        document.fonts.addEventListener("loadingdone", function () {
            fitted.forEach(function (view) {
                view._fitOptionsKey = null;
                fit_later(view);
            });
        });

    function attach(view, config) {
        {# the bound of the project: a maxWidth written by fitOptions in a copied config is not one #}
        var written = config.fitOptionsWritten !== undefined && config.maxWidth === config.fitOptionsWritten;
        view._fitOptionsMax = written ? config.fitOptionsProjectMax : config.maxWidth;
        fitted.push(view);
        view.attachEvent("onDestruct", function () {
            fitted.splice(fitted.indexOf(view), 1);
            stop_waiting_focus(view);
        });
        view.attachEvent("onAfterRender", function () {
            fit_later(view);
        });
        view.attachEvent("onViewShow", function () {
            fit_later(view);
        });
        view.attachEvent("onViewResize", function () {
            set_title(view);
        });
        view.attachEvent("onChange", function () {
            set_title(view);
        });
    }

    NAMES.forEach(function (name) {
        var view = resolve(webix.ui[name]);
        var init = view.prototype.$init;
        view.prototype.$init = function (config) {
            var result = init.apply(this, arguments);
            {# multicombo and multiselect inherit this init; a width given to the field wins #}
            if (config && config.fitOptions && NAMES.indexOf(this.name) >= 0 && !config.width && !config.inputWidth)
                attach(this, config);
            return result;
        };
    });
})();
