"""The rows of the nested examples: the forms of a chapter and of a paragraph, the inlines of the paragraphs"""

from django_webix.forms import WebixModelForm, WebixStackedInlineFormSet, WebixTabularInlineFormSet
from library.models import Chapter, Paragraph


# [start-forms]
class ChapterForm(WebixModelForm):
    """Number and title of a chapter, the number narrow"""

    label_width = 80

    class Meta:
        model = Chapter
        fields = ["number", "title"]
        localized_fields = "__all__"

    @property
    def get_elements(self) -> dict[str, dict]:
        """The width of the number: its column in a table, label and field in a panel"""
        elements = super().get_elements
        elements[self.add_prefix("number")].update({"width": 160})
        return elements


class ChapterPanelForm(ChapterForm):
    """A chapter in a panel: its fields on one row, the paragraphs follow"""

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """Number, title and the delete command on one row, with the hidden fields of the inline row"""
        fs = self.get_elements
        return [
            {
                "cols": [
                    fs[self.add_prefix("number")],
                    fs[self.add_prefix("title")],
                    fs[self.add_prefix("id")],
                    fs[self.add_prefix("book")],
                    fs[self.add_prefix("DELETE")],
                    fs[self.add_prefix("DELETE-icon")],
                ]
            },
        ]


class ParagraphForm(WebixModelForm):
    """Title and length of a paragraph, the length narrow"""

    label_width = 80

    class Meta:
        model = Paragraph
        fields = ["title", "lines"]
        localized_fields = "__all__"

    @property
    def get_elements(self) -> dict[str, dict]:
        """The width of the lines: their column in a table, label and field in a panel"""
        elements = super().get_elements
        elements[self.add_prefix("lines")].update({"width": 160})
        return elements


class ParagraphPanelForm(ParagraphForm):
    """A paragraph in a panel, as compact as a row"""

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """Title, lines and the delete command on one row, with the hidden fields of the inline row"""
        fs = self.get_elements
        return [
            {
                "cols": [
                    fs[self.add_prefix("title")],
                    fs[self.add_prefix("lines")],
                    fs[self.add_prefix("id")],
                    fs[self.add_prefix("chapter")],
                    fs[self.add_prefix("DELETE")],
                    fs[self.add_prefix("DELETE-icon")],
                ]
            },
        ]


# [end-forms]


# [start-paragraphs]
class ParagraphTabularInline(WebixTabularInlineFormSet):
    """The paragraphs of a chapter as rows of a table"""

    model = Paragraph
    form_class = ParagraphForm
    factory_kwargs = {"extra": 0}


class ParagraphStackedInline(WebixStackedInlineFormSet):
    """The paragraphs of a chapter as panels"""

    model = Paragraph
    form_class = ParagraphPanelForm
    factory_kwargs = {"extra": 0}


# [end-paragraphs]
