{# Italian locale settings for pivot and calendar #}

webix.i18n.locales['it-IT'].pivot = {
    avg: 'media',
    apply: "Applica",
    cancel: "Annulla",
    columns: "Colonne",
    count: "conteggio",
    fields: "Campi",
    filters: "Filtri",
    groupBy: "Raggruppa per",
    max: "max",
    min: "min",
    operationNotDefined: "Operazione non definita",
    pivotMessage: "Clicca per personalizzare",
    rows: "Righe",
    select: "selezione",
    sum: "somma",
    text: "testo",
    total: "Totale",
    values: "Valori",
    windowTitle: "Configurazione",
    windowMessage: "[Trascinare i campi di sinistra nella sezione desiderata]",
};
webix.i18n.locales['it-IT'].calendar['done']= "Fatto"

webix.i18n.locales['it-IT'].fullDateFormat = "%d/%m/%Y %H:%i:%s"

{# values casts #}

function isNumberCheck(val) {
    if (val.match(/^\d+\.\d+$/) || val.match(/^\d+\,\d+$/) || val.match(/^-{0,1}\d+$/)) {
        return true;
    } else {
        return false;
    }
}
