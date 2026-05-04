{# Autocomplete helper functions for Webix combo/multicombo #}

function set_autocomplete_reload(selector, QS, finally_function) {
    var a = $$(selector);
    {# selector removed from DOM (user navigated away during async call) #}
    if (!a) return;
    var d = a.getList();
    if(a.config.view === 'multicombo' || a.config.view === 'multiselect'){
        if(d.config.dataFeed == undefined) {
            d.define('dataFeed', QS);
        }else{
            d.config.dataFeed = QS
        }
        d.clearAll();
    } else {
        var b = $$(a.config.suggest);
        var c = b.getBody();
        if(c.config.dataFeed == undefined) {
            c.define('dataFeed', QS);
        }else{
            c.config.dataFeed = QS
        }
        c.clearAll();
        c.refresh();
    }
    if (finally_function==undefined){
        finally_function=function(){}
    }
    d.load(QS + '&filter[value]=').finally(finally_function);
    d.refresh();
}

function set_autocomplete_value(selector, QS, value, finally_function) {
    var a = $$(selector);
    {# selector removed from DOM (user navigated away during async call) #}
    if (!a) return;
    var d = a.getList();
    if(a.config.view === 'multicombo' || a.config.view === 'multiselect'){
        if(d.config.dataFeed == undefined) {
            d.define('dataFeed', QS);
        }else{
            d.config.dataFeed = QS
        }
        d.clearAll();
    }else {
        var b = $$(a.config.suggest);
        var c = b.getBody();
        if(c.config.dataFeed == undefined) {
            c.define('dataFeed', QS);
        }else{
            c.config.dataFeed = QS
        }
        c.refresh();
    }
    d.load(QS + '&filter[value]=' + value).finally(finally_function);
    d.refresh();
}

function set_autocomplete(selector, QS, finally_function, no_reload) {
    var a = $$(selector);
    {# selector removed from DOM (user navigated away during async call) #}
    if (!a) return;
    var d = a.getList();
    if(a.config.view === 'multicombo' || a.config.view === 'multiselect'){
        d.define('dataFeed', QS);
        d.clearAll();
    }else {
        var b = $$(a.config.suggest);
        var c = b.getBody();
        if(c.config.dataFeed == undefined) {
            c.define('dataFeed', QS);
        }else{
            c.config.dataFeed = QS
        }
        c.refresh();
    }
    if (no_reload!=true){
        d.load(QS + '&filter[value]=').finally(finally_function);
        d.refresh();
    }
}


function set_autocomplete_empty(selector, QS, finally_function) {
    var a = $$(selector);
    {# selector removed from DOM (user navigated away during async call) #}
    if (!a) return;
    var d = a.getList();
    d.load(QS + '&filter[value]=').finally(finally_function);
}
