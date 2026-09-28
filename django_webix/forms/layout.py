"""Layout helpers for the blocks a form returns from ``get_fieldsets``.

There is no equivalent of the Django admin fieldset with its ``classes``, so a form
that wants the rarely used settings out of the way has to build the block itself:
the same accordion ends up rewritten in every project.
"""

from typing import Any

from django.utils.encoding import force_str


def collapsible_group(
    label: str,
    elements: list[dict[str, Any]],
    collapsed: bool = True,
    group_id: str | None = None,
) -> dict[str, Any]:
    """
    A titled group of fields that opens and closes on a click.

    Whatever is inside stays part of the form: closing hides the fields, it never
    clears them. Pass ``collapsed=False`` when the form came back rejected, or the
    message would sit behind a closed header. ``group_id`` names the accordion so a
    script can open it later.
    """
    item: dict[str, Any] = {"header": force_str(label), "body": {"rows": list(elements)}}
    if group_id is not None:
        item["id"] = group_id
    return {
        "view": "accordion",
        "multi": True,
        "type": "clean",
        "collapsed": bool(collapsed),
        "rows": [item],
    }
