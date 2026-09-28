"""Widgets that name the Webix view they want to be rendered as.

``get_elements`` picks a view from the type of the Django field, which is right for a
date and blind for anything a project layers on a plain text field. A ``webix_element``
dict on the widget is merged last into the element: the attribute is the whole
contract, and any widget of any package can carry one.
"""

from django import forms


class WebixColorInput(forms.TextInput):
    """
    A colour, rendered as the Webix picker instead of a text box.

    Only how the value is asked for changes, never what is stored.
    """

    webix_element = {
        "view": "colorpicker",
        "suggest": {"type": "colorselect", "body": {"button": True}},
    }
