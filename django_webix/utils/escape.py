import re

from django.utils.html import conditional_escape
from django.utils.safestring import SafeString, mark_safe


def escape_webix(value: object) -> SafeString:
    """
    Text for a Webix string template or for HTML: HTML escaped (unless already safe) and with the Webix template
    syntax (`#` and `{`) written as entities, so the browser shows it as typed and Webix runs none of it.
    """
    # Webix compiles every string `template` (and `tooltip`, accordion `header`) with Function(): `#name#`, `{obj.x}`
    # and `{common.x()}` become JavaScript. A numeric entity is kept, since its `;` stops the `#...#` pattern.
    return mark_safe(
        re.sub(
            r"&#(?:\d+|[xX][0-9a-fA-F]+);|[#{]",
            lambda match: {"#": "&#35;", "{": "&#123;"}.get(match.group(), match.group()),
            str(conditional_escape(value)),
        )
    )
