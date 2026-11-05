{# Core AJAX functions: load_js, loading, webix_post #}
{% load static i18n %}

/**
 * Helper to send request (ajax or http redirect)
 *
 * @param lnk url of the new request
 * @param hide specify whether to hide the loading area (defaults false)
 * @param area location to add theloader (defaults to webix_container_id django tag)
 * @param method http method [GET, POST, etc.] (defaults to GET)
 * @param data data to send to request (defaults to {})
 * @param headers header to send to request (defaults to undefined)
 * @param dataType type of expected response (defaults to script)
 * @param abortAllPending if ajax and true, then abort pending requests (defaults to false)
 * @param done function to call at the end of request (success) (by default it resizes the webix ui and hides the overlay)
 * @param fail function to call when request fails (error) (by default it shows an error alert)
 * @param always function to call in any case (by default it does nothing)
 * @param ajaxExtra extra dict to merge with ajax params (defaults to {})
 * @param enableHistory whether to enable history change (sets lnk in the url) (defaults to true if tag history_enable evaluates to true)
 * @param overlay whether to automatically show and hide the overlay, only if dataType evaluates to json (defaults to true)
 */
function load_js(lnk, hide, area, method, data, headers, dataType, abortAllPending, done, fail, always, ajaxExtra, enableHistory, overlay) {
    asyncRequest = typeof asyncRequest !== 'undefined' ? asyncRequest : true;
    method = typeof method !== 'undefined' ? method : 'GET';
    data = typeof data !== 'undefined' ? data : {};
    dataType = typeof dataType !== 'undefined' ? dataType : 'script';
    hide = typeof hide !== 'undefined' ? hide : false;
    ajaxExtra = typeof ajaxExtra !== 'undefined' ? ajaxExtra : {};
    enableHistory = typeof enableHistory !== 'undefined' ? enableHistory : true;
    overlay = typeof overlay !== 'undefined' ? overlay : true;

    if (dataType !== 'json' && (lnk === null || lnk === undefined || lnk === '')) {
        console.warn('load_js called with empty lnk, aborting');
        return;
    }

    if (abortAllPending == true) {
        $.xhrPoolAbortAll();
    }
    if (data == headers) {
        data = {};
    }
    if (area === undefined || area === '' || area === null) {
        area = '{{ webix_container_id }}';
    }
    if (hide === true) {
        webix.ui([], $$(area));
    }

    if (dataType == 'json') {
        if (overlay === true) {
            $$(area).showOverlay("<img src='{% static 'django_webix/loading.gif' %}'>");
        }
        $.ajax($.extend({
            url: lnk,
            dataType: "json",
            type: method,
            data: data,
        }, ajaxExtra)).done(function (msg) {
            if (typeof done === 'function') {
                return done(msg);
            } else {
                if (overlay === true) {
                    webix.ui.resize();
                    $$(area).hideOverlay();
                }
                return msg;
            }
        }).fail(function (xhr, textStatus) {
            if (typeof fail === 'function') {
                return fail(xhr, textStatus);
            } else {
                    {# status 0: request cancelled (navigating away or network dropped); 401: expired session, see ajaxError #}
                    if (textStatus!='abort' && xhr.status!==0 && xhr.status!==401) {
                        webix.alert('{{_("Server error")|escapejs}}')
                    }
            }
        }).always(function (data, textStatus, errorThrown) {
            if (typeof always === 'function') {
                always(data, textStatus, errorThrown);
            }
        })
    } else {
        if (lnk != null && lnk !== '') {

            if ($$('{{ webix_overlay_container_id }}') !== undefined && $$('{{ webix_overlay_container_id }}') !== null && $$('{{ webix_overlay_container_id }}').showOverlay !== undefined)
                $$('{{ webix_overlay_container_id }}').showOverlay("<img src='{% static 'django_webix/loading.gif' %}'>");
            else if ($$(area) !== undefined && $$(area) !== null && $$(area).showOverlay !== undefined)
                $$(area).showOverlay("<img src='{% static 'django_webix/loading.gif' %}'>");

            var nativeXhr = null;
            $.ajax($.extend({
                url: lnk,
                type: method,
                data: data,
                headers: headers,
                dataType: dataType,
                {# keep the native request: jqXHR does not expose responseURL #}
                xhr: function () {
                    nativeXhr = $.ajaxSettings.xhr();
                    return nativeXhr;
                },
            }, ajaxExtra)).done(function (msg) {
                if (typeof done === 'function') {
                    return done(msg);
                } else {
                    if ($$('{{ webix_overlay_container_id }}') !== undefined && $$('{{ webix_overlay_container_id }}') !== null && $$('{{ webix_overlay_container_id }}').hideOverlay !== undefined)
                        $$('{{ webix_overlay_container_id }}').hideOverlay();
                    else if ($$(area) !== undefined && $$(area) !== null && $$(area).hideOverlay !== undefined)
                        $$(area).hideOverlay();
                    webix.ui.fullScreen();
                    if (navigator.userAgent.indexOf('MSIE') !== -1 || navigator.appVersion.indexOf('Trident/') > 0) {
                        var evt = document.createEvent('UIEvents');
                        evt.initUIEvent('resize', true, false, window, 0);
                        window.dispatchEvent(evt);
                    } else {
                        window.dispatchEvent(new Event('resize'));
                    }
                    // change state
                    {% if history_enable %}
                    if (enableHistory == true) {
                        var tabVal = ($$('main_content_right') != undefined) ? $$('main_content_right').getValue() : null;
                        {# a non GET request redirected elsewhere (e.g. delete confirmation): the state becomes the final url and replaces the page that sent it, so reload and back do not reopen it #}
                        var redirectUrl = null;
                        if (method.toUpperCase() !== 'GET' && nativeXhr !== null && nativeXhr.responseURL) {
                            var finalUrl = new URL(nativeXhr.responseURL);
                            var requestUrl = new URL(lnk, window.location.href);
                            if (finalUrl.pathname + finalUrl.search !== requestUrl.pathname + requestUrl.search) {
                                redirectUrl = finalUrl.pathname + finalUrl.search;
                            }
                        }
                        var stateLnk = (redirectUrl !== null) ? redirectUrl : lnk;
                        var extra_url = '?state=' + encodeURIComponent(stateLnk);
                        if (tabVal != null) {
                            extra_url += '&tab=' + encodeURIComponent(tabVal);
                        }
                        if (redirectUrl !== null) {
                            history.replaceState({ lnk: redirectUrl, tab: tabVal }, '', extra_url);
                        } else {
                            {# dedup: skip pushState if current state already matches lnk (avoid duplicate entries on double click / reload) #}
                            var currentState = new URLSearchParams(window.location.search).get('state');
                            if (currentState !== lnk) {
                                history.pushState({ lnk: lnk, tab: tabVal }, '', extra_url);
                            }
                        }
                    }
                    {% endif %}
                }
            }).fail(function (xhr, textStatus) {
                if (typeof fail === 'function') {
                    return fail(xhr, textStatus);
                } else {
                    if ($$('{{ webix_overlay_container_id }}') !== undefined && $$('{{ webix_overlay_container_id }}') !== null && $$('{{ webix_overlay_container_id }}').hideOverlay !== undefined)
                        $$('{{ webix_overlay_container_id }}').hideOverlay();
                    else if ($$(area) !== undefined && $$(area) !== null && $$(area).hideOverlay !== undefined)
                        $$(area).hideOverlay();
                    if (xhr.status==403){
                        webix.alert('{{_("Permission denied")|escapejs}}')
                    {# status 0: request cancelled (navigating away or network dropped); 401: expired session, see ajaxError #}
                    } else if (textStatus!='abort' && xhr.status!==0 && xhr.status!==401) {
                        webix.alert('{{_("Server error")|escapejs}}')
                    }
                }
            }).always(function (data, textStatus, errorThrown) {
                if (typeof always === 'function') {
                    always(data, textStatus, errorThrown);
                }
            });
        }
    }
}


function loading(url, blank, move_focus) {
    if (blank != undefined) {
        if (url != '') {
            window.open(url, '_blank');
        }
    } else {
        if (url != '') {
            document.location.href = url;
        }
    }
}

{# webix.ajax si fa riconoscere da WebixAjaxLoginRedirectMiddleware, solo sullo stesso dominio per non cambiare le chiamate verso servizi esterni #}
webix.attachEvent("onBeforeAjax", function (mode, url, data, xhr, headers) {
    if (new URL(url, window.location.href).origin === window.location.origin) {
        headers["X-Webix-Ajax"] = "1";
    }
});

/**
 * Sessione scaduta: il middleware risponde 401 con login_url, si avvisa una volta sola e si torna al login
 *
 * @param xhr request answered by the server (webix.ajax or jQuery)
 */
function webix_login_required_notice(xhr) {
    if (xhr.status !== 401 || window.webix_login_required) {
        return;
    }
    var login_url;
    try {
        login_url = JSON.parse(xhr.responseText).login_url;
    } catch (e) {
        return;
    }
    if (!login_url) {
        return;
    }
    window.webix_login_required = true;
    webix.modalbox({
        title: "{{_("User is not authenticated")|escapejs}}",
        buttons: ["OK"],
        width: 500,
        text: "{{_("You are no longer authenticated, please login again.")|escapejs}}"
    }).then(function (result) {
        loading(login_url);
    });
}

webix.attachEvent("onAjaxError", webix_login_required_notice);

$(document).ajaxError(function (event, xhr) {
    webix_login_required_notice(xhr);
});

/**
 * sends a request to the specified url from a form. this will change the window location.
 * @param {string} path the path to send the post request to
 * @param {object} params the paramiters to add to the url
 */
function webix_post(path, params) {

    // The rest of this code assumes you are not using a library.
    // It can be made less wordy if you use one.
    var form = document.createElement('form');
    form.method = 'post';
    form.action = path;

    var hiddenField = document.createElement('input');
    hiddenField.type = 'hidden';
    hiddenField.name = 'csrfmiddlewaretoken';
    hiddenField.value = getCookie('csrftoken');
    form.appendChild(hiddenField);

    for (var key in params) {
        if (params.hasOwnProperty(key)) {
            var hiddenField = document.createElement('input');
            hiddenField.type = 'hidden';
            hiddenField.name = key;
            hiddenField.value = params[key];
            form.appendChild(hiddenField);
        }
    }

    document.body.appendChild(form);
    form.submit();
}
