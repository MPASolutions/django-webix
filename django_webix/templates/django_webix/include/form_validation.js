{% load i18n django_webix_utils %}

/**
 * Returns if a field required is not empty
 *
 * @param field_name
 * @param value
 * @returns {boolean}
 */
function isNotEmpty(field_name, value) {
    if (value === undefined){
        throw new Error('ERROR: {field name:'+field_name+' value:'+value+'}');
    }
    if ($$("id_" + field_name)!=undefined) {
        $$("id_" + field_name).define("tooltip", '{{_("Required field")|escapejs}}');
    }
    return value != null && value !== '';
}

/**
 * Returns if a field contains an email address
 *
 * @param field_name
 * @param value
 * @returns {*}
 */
function isEmail(field_name, value) {
    if (value === undefined){
        throw new Error('ERROR: {field name:'+field_name+' value:'+value+'}');
    }
    $$("id_" + field_name).define("tooltip", '{{_("Invalid email")|escapejs}}');
    var re = /^([\w-]+(?:\.[\w-]+)*)@((?:[\w-]+\.)*\w[\w-]{0,66})\.([a-z]{2,63}(?:\.[a-z]{2})?)$/i;
    if (value == null || value === '')
        return true;
    return re.test(value);
}

/**
 * Returns if a value is a number or a numeric string (same rule as $.isNumeric, removed in jQuery 4)
 *
 * @param value
 * @returns {boolean}
 */
function isNumeric(value) {
    var type = typeof value;
    return (type === "number" || type === "string") && !isNaN(value - parseFloat(value));
}

/**
 * Returns if a field contains an integer
 *
 * @param value
 * @returns {*}
 */
function isInt(value) {
    if (value === undefined){
        throw new Error('ERROR: {field name:'+field_name+' value:'+value+'}');
    }
    if (value == undefined) {
        return true;
    }
    else if (String(value).indexOf('.') >= 0 || String(value).indexOf(',') >= 0) {
        return false;
    }
    return (isNumeric(value) && Math.floor(value) === Number(value));
}

/**
 * Returns if a field contains an integer and checks if it's inside the min/max range
 *
 * @param field_name
 * @param value
 * @param max
 * @param min
 * @returns {boolean}
 */
function isInteger(field_name, value, max, min) {
    if (value === undefined){
        throw new Error('ERROR: {field name:'+field_name+' value:'+value+'}');
    }
    if (value !== '') {
        if (isInt(value) === false) {
            $$("id_" + field_name).define("tooltip", '{{_("Not integer field")|escapejs}}');
            return false;
        }
        if (Number(value) < Number(min)) {
            $$("id_" + field_name).define("tooltip", '{{_("Value less than ")|escapejs}}' + min);
            return false;
        }
        if (Number(value) > Number(max)) {
            $$("id_" + field_name).define("tooltip", '{{_("Value greater than ")|escapejs}}' + max);
            return false;
        }
    }
    return true;
}

/**
 * Returns if a field contains a number and checks if it's inside the min/max range
 *
 * @param field_name
 * @param value
 * @param max
 * @param min
 * @returns {boolean}
 */
function isNumber(field_name, value, max, min) {
    if (value === undefined){
        throw new Error('ERROR: {field name:'+field_name+' value:'+value+'}');
    }

    if (!isNumeric(value)) {
        value = value.replace(',', '.');
    }
    value = Number(value);

    if (value === undefined) {
        return true;
    }
    if(isNaN(value)){
        return false;
    }
    if (value !== '' && value !== parseFloat(value)) {
        $$("id_" + field_name).define("tooltip", '{{_("Not decimal field")|escapejs}}');
        return false;
    }
    if (value < min) {
        $$("id_" + field_name).define("tooltip", '{{_("Value less than ")|escapejs}}' + min);
        return false;
    }
    if (value > max) {
        $$("id_" + field_name).define("tooltip", '{{_("Value greater than ")|escapejs}}' + max);
        return false;
    }
    return true;
}

/**
 * Returns if a field contains a string and checks it's length
 *
 * @param field_name
 * @param value
 * @param max
 * @param min
 * @returns {boolean}
 */
function isString(field_name, value, max, min) {
    if (value === undefined){
        throw new Error('ERROR: {field name:'+field_name+' value:'+value+'}');
    }
    if (value !== null) {
        if (value.length < min) {
            $$("id_" + field_name).define("tooltip", '{{_("String shorter than ")|escapejs}}' + min);
            return false;
        }
        if (value.length > max) {
            $$("id_" + field_name).define("tooltip", '{{_("String longer than ")|escapejs}}' + max);
            return false;
        }
    }
    return true;
}
