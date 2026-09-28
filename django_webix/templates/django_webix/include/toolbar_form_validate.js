/**
 * Returns if a form is valid
 *
 * @returns {boolean}
 */
function form_validate(webix_id) {
    var form_data_webix_elements = [];
    form_data_webix_elements.push($$(webix_id));

    var status = true;

    $.each(form_data_webix_elements, function (index, value) {
        var valid = value.validate({hidden: true, disabled: true});
        if (valid == false) {
            status = false;
        }
    });

    if (status === false && typeof dw_reveal_invalid_rows === "function") {
        // Hidden elements are validated too, so an inline row on another page or
        // inside a closed panel can refuse the save from out of sight. Webix has
        // just marked what failed: this is the moment to show it to somebody.
        dw_reveal_invalid_rows();
    }

    return status;
}
