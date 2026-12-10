{# the notice can already be open, shown by the onAjaxError handler of ajax.js #}
if (!window.webix_login_required) {
    window.webix_login_required = true;
    webix.modalbox({
        title: "{{_("User is not authenticated")|escapejs}}",
        buttons: ["OK"],
        width: 500,
        text: "{{_("You are no longer authenticated, please login again.")|escapejs}}"
    }).then(function (result) {
        loading("{{ login_url }}");
    });
}
