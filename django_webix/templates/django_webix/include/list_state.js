var {{ view_prefix }}datatable_disable_savestate = true;

function {{ view_prefix }}save_state(area) {
    _state = {{ view_prefix }}get_state_ui();
    if (_state!=undefined) {
        webix.storage.local.put('{{ view_prefix }}datatable_state', _state);
    }
}

function {{ view_prefix }}set_preload_state() {
    _state = {{ view_prefix }}get_state();
    if (_state) {
        _state['grid']['scroll'] = {x: 0, y: 0};
        _state['page'] = 0;
        webix.storage.local.put('{{ view_prefix }}datatable_state', _state);
    }
}

{% comment %}
Rebuild a saved state on the current columns: the column order always comes from the datatable configuration
(columns differ between contexts and a saved order with missing or appended columns breaks webix spans and
headermenu), from the saved state only the hidden columns and the widths, by id.
New columns keep their default visibility.
{% endcomment %}
function {{ view_prefix }}align_state_grid(grid) {
    if (!grid)
        return grid;
    var current_state = $$('{{ view_prefix }}datatable').getState();
    var current = current_state.order;
    var existing = {};
    var known = {};
    var hidden = {};
    var size = {};
    current.forEach(function (id) { existing[id] = true; });
    (grid.order || grid.ids || []).forEach(function (id) { known[id] = true; });
    (grid.ids || []).forEach(function (id, i) { size[id] = grid.size ? grid.size[i] : -1; });
    (grid.hidden || []).forEach(function (id) {
        if (existing[id])
            hidden[id] = true;
    });
    (current_state.hidden || []).forEach(function (id) {
        if (!known[id])
            hidden[id] = true;
    });

    grid.order = current.slice();
    grid.hidden = current.filter(function (id) { return hidden[id]; });
    grid.ids = current.filter(function (id) { return !hidden[id]; });
    grid.size = grid.ids.map(function (id) { return id in size ? size[id] : -1; });
    return grid;
}

function {{ view_prefix }}restore_state_grid() {
    selector_grid = '{{ view_prefix }}datatable';
    var state = webix.storage.local.get(selector_grid + "_state");
    if (state) {
        try { {#  if list change for different user etc... #}
            $$(selector_grid).setState({{ view_prefix }}align_state_grid(state.grid));
        } catch (error) {
            {# a failed setState leaves the datatable events blocked #}
            $$(selector_grid).unblockEvent();
            {{ view_prefix }}drop_state();
        }
    }
}

function {{ view_prefix }}restore_initial_state() {
    selector_grid = '{{ view_prefix }}datatable';
    webix.storage.local.put('{{ view_prefix }}datatable_state', {{ view_prefix }}initial_state);
}

function {{ view_prefix }}restore_state_page() {
    selector_grid = '{{ view_prefix }}datatable';
    var state = webix.storage.local.get(selector_grid + "_state");
    if (state) {
        page = parseInt(state.page);
        $$(selector_grid).setPage(page);
    }
}

function {{ view_prefix }}restore_scroll_position() {
    selector_grid = '{{ view_prefix }}datatable';
    var state = webix.storage.local.get(selector_grid + "_state");
    if (state) {
        $$('{{ view_prefix }}datatable').scrollTo(parseInt(state.grid.scroll.x),parseInt(state.grid.scroll.y));
    }
}

function {{ view_prefix }}get_state_ui() {
    selector_grid = '{{ view_prefix }}datatable';
    if ($$(selector_grid)!=undefined) {
        return {
            'grid': $$(selector_grid).getState(),
            'page': $$(selector_grid).getPage(),
        }
    } else {
        return undefined
    }
 }

function {{ view_prefix }}get_state() {
    selector_grid = '{{ view_prefix }}datatable';
    var state = webix.storage.local.get(selector_grid + "_state");
    if (state) {
        return state
    } else {
        return undefined
    }
}

function {{ view_prefix }}drop_state() {
    selector_grid = '{{ view_prefix }}datatable';
    var state = webix.storage.local.get(selector_grid + "_state");
    if (state) {
        return webix.storage.local.remove(selector_grid + "_state");
    }
}
