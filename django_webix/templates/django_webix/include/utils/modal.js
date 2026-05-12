{# Modal popup and image management utilities #}
{% load i18n %}

function makeid() {
    var text = "";
    var possible = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
    for (var i = 0; i < 5; i++)
        text += possible.charAt(Math.floor(Math.random() * possible.length));
    return text;
}

function image_modal(url, width, height, id) {
    if ($$(id) != undefined){
        $$(id).close();
    }
    webix.ui({
        id: id,
        view: "window",
        height: height,
        width: width,
        head: {
            view: "toolbar", cols: [
                {view: "label", label: "{{_("Image")|escapejs}}"},
                {
                    view: "tootipButton",
                    label: '{{_("Close")|escapejs}}',
                    width: 100,
                    align: 'right',
                    click: "if ($$('" + id + "')) $$('" + id + "').close();"
                }
            ]
        },
        position: "center",
        body: {
            template: "<img src='" + url + "'>"
        }
    }).show();
}

function preloadImage(url) {
    var img = new Image();
    img.src = url + '?t=' + makeid();
}
