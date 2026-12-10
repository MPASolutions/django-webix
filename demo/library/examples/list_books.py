"""List of the books: column filters, sort and paging on the server, actions on the selected rows"""

from django.db.models import QuerySet, Sum
from django.http import HttpRequest, JsonResponse
from django.utils.decorators import method_decorator
from django.utils.html import escapejs
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _, ngettext
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixListView
from django_webix.views.generic.actions import multiple_delete_action
from django_webix.views.generic.decorators import action_config
from library.models import Book


# [start-action]
@action_config(
    action_key="mark_unavailable",
    response_type="json",
    short_description=_("Mark as unavailable"),
    allowed_permissions=["change"],
    icon="fas fa-ban",
)
def mark_unavailable_action(self: WebixListView, request: HttpRequest, qs: QuerySet) -> JsonResponse:
    """The selected books go out of stock"""
    count = qs.update(available=False)
    message = ngettext("%(count)d book marked as unavailable.", "%(count)d books marked as unavailable.", count)
    return JsonResponse({"status": True, "message": message % {"count": count}, "redirect_url": self.get_url_list()})


# [end-action]


# [start-list]
@method_decorator(script_login_required, name="dispatch")
class BookListView(WebixListView):
    """Every book of the library, 25 rows at a time"""

    model = Book
    title = _("Books")
    enable_json_loading = True  # rows, filters, sort and paging go through the server
    paginate_count_default = 25
    order_by = ("title",)
    actions = [multiple_delete_action, mark_unavailable_action]

    fields = [
        {
            "field_name": "title",
            "datalist_column": format_lazy(
                '{{id: "title", serverFilterType: "icontains", header: ["{}", {{content: "serverFilter"}}], '
                'fillspace: true, minWidth: 220, sort: "server"}}',
                escapejs(_("Title")),
            ),
        },
        {
            # the options of the filter are the names in the table, sent by the view as author__name_options
            "field_name": "author__name",
            "datalist_column": format_lazy(
                '{{id: "author__name", serverFilterType: "exact", header: ["{}", {{content: "serverRichSelectFilter", '
                'options: author__name_options}}], width: 190, sort: "server"}}',
                escapejs(_("Author")),
            ),
        },
        {
            "field_name": "published",
            "datalist_column": format_lazy(
                '{{id: "published", serverFilterType: "range", header: ["{}", {{content: "serverDateRangeFilter"}}], '
                'format: webix.i18n.dateFormatStr, width: 130, sort: "server"}}',
                escapejs(_("Published")),
            ),
        },
        {
            "field_name": "pages",
            "datalist_column": format_lazy(
                '{{id: "pages", serverFilterType: "numbercompare", header: ["{}", {{content: "serverFilter"}}], '
                'css: {{"text-align": "right"}}, width: 90, sort: "server"}}',
                escapejs(_("Pages")),
            ),
        },
        {
            "field_name": "price",
            "footer": Sum("price"),  # computed on the filtered rows, not only on the page
            "datalist_column": format_lazy(
                '{{id: "price", serverFilterType: "numbercompare", header: ["{}", {{content: "serverFilter"}}], '
                'css: {{"text-align": "right"}}, format: webix.i18n.priceFormat, width: 100, sort: "server", '
                'footer: {{css: {{"text-align": "right", "font-weight": "bold"}}, format: webix.i18n.priceFormat}}}}',
                escapejs(_("Price")),
            ),
        },
        {
            "field_name": "available",
            "datalist_column": format_lazy(
                '{{id: "available", serverFilterType: "", template: custom_checkbox_yesnonone, '
                'header: ["{}", {{content: "serverSelectFilter", options: [{{id: "True", value: "{}"}}, '
                '{{id: "False", value: "{}"}}]}}], css: {{"text-align": "center"}}, width: 100, sort: "server"}}',
                escapejs(_("Available")),
                escapejs(_("Yes")),
                escapejs(_("No")),
            ),
        },
    ]


# [end-list]
