{# CSRF cookie handling and jQuery/Webix CSRF setup #}

function getCookie(name) {
    var cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        var cookies = document.cookie.split(';');
        for (var i = 0; i < cookies.length; i++) {
            var cookie = jQuery.trim(cookies[i]);
            // Does this cookie string begin with the name we want?
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

function csrfSafeMethod(method) {
    // these HTTP methods do not require CSRF protection
    return (/^(GET|HEAD|OPTIONS|TRACE)$/.test(method));
}

$.xhrPool = [];
$.xhrPoolAbortAll = function () {
    {# abort() fires the global "complete" below, which splices $.xhrPool: iterating it directly skips every other request #}
    var pool = $.xhrPool;
    $.xhrPool = [];
    pool.forEach(function (xhr) {
        xhr.abort();
    });
};

$.ajaxSetup({
    beforeSend: function (xhr, settings) {
        $.xhrPool.push(xhr);
        if (!csrfSafeMethod(settings.type) && !this.crossDomain) {
            var csrftoken = getCookie('csrftoken');
            xhr.setRequestHeader("X-CSRFToken", csrftoken);
        }
    },
    complete: function (xhr) {
        var index = $.xhrPool.indexOf(xhr);
        if (index > -1) {
            $.xhrPool.splice(index, 1);
        }
    }
});

{# csrf set webix #}

webix.attachEvent("onBeforeAjax", function (mode, url, data, xhr, headers) {
    var csrftoken = getCookie('csrftoken');
    headers["X-CSRFToken"] = csrftoken;
});
