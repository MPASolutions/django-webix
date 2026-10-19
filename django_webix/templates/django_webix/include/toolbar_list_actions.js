{% load i18n %}

/**
 * Fits the actions in the toolbar. When they do not fit on one line, every label of more than one
 * word goes on two balanced lines and its item is as wide as the longer line: with plain CSS a
 * wrapped label keeps the whole width it was given.
 */
function {{ view_prefix }}actions_menu_fit(menu) {
    {# the delayed call can arrive after a page change has already destroyed the menu #}
    if (!menu.$view) return;
    var items = menu.$view.querySelectorAll(".webix_list_item");
    var available = menu.$view.clientWidth - 6;
    if (available <= 0) return;
    var widths = [];
    var total = 0;
    for (var i = 0; i < items.length; i++) {
        {# measured at its natural width, before the toolbar shrinks it #}
        items[i].style.flex = "0 0 auto";
        items[i].style.whiteSpace = "nowrap";
        widths.push(items[i].getBoundingClientRect().width);
        items[i].style.flex = "";
        items[i].style.whiteSpace = "";
        total += widths[i];
    }
    if (total <= available) return;
    var probe = document.createElement("span");
    probe.style.cssText = "position:absolute;visibility:hidden;white-space:nowrap;";
    document.body.appendChild(probe);
    var measure = function (text, node) {
        probe.style.font = getComputedStyle(node).font;
        probe.textContent = text;
        return probe.getBoundingClientRect().width;
    };
    for (var n = 0; n < items.length; n++) {
        var node = items[n];
        var text = Array.prototype.filter.call(node.childNodes, function (child) {
            return child.nodeType === 3;
        }).map(function (child) {
            return child.textContent;
        }).join("").trim();
        var words = text.split(" ");
        if (words.length < 2) continue;
        var line = measure(text, node);
        var best = line;
        for (var k = 1; k < words.length; k++) {
            best = Math.min(best, Math.max(measure(words.slice(0, k).join(" "), node), measure(words.slice(k).join(" "), node)));
        }
        {# one pixel more, or a rounding sends the longer line on a third one #}
        node.style.flex = "0 1 " + Math.ceil(widths[n] - line + best + 1) + "px";
    }
    document.body.removeChild(probe);
}

var {{ view_prefix }}toolbar_actions = [{
  view:"menu",
  id: "{{ view_prefix }}actions_menu",
  data:{{ view_prefix }}actions_list,
  autowidth: true,
  on:{
    onMenuItemClick:function(id){
        item = this.getMenuItem(id);
        if (item.disable==undefined) {
            {{ view_prefix }}prepare_actions_execute(item.id);
        }
    },
    onAfterRender: function () {
        var menu = this;
        {# the toolbar gets its width after the render, and the menu has no resize event of its own #}
        webix.delay({{ view_prefix }}actions_menu_fit, null, [menu]);
        if (menu.config.fit_on_resize !== undefined) return;
        menu.config.fit_on_resize = webix.attachEvent("onResize", function () {
            webix.delay({{ view_prefix }}actions_menu_fit, null, [menu]);
        });
        menu.attachEvent("onDestruct", function () {
            webix.detachEvent(menu.config.fit_on_resize);
        });
    }
  },
  {% block type_actions %}
  css: 'actionToolbar',
  // another style to have separated buttons
  // css: 'actionToolbarButtons',
  type: {
      subsign:true,
  },
  {% endblock %}
}];
