import types
from collections.abc import Generator

from django.contrib.admin.utils import NestedObjects
from django.db.models import Model
from django.utils.encoding import force_str
from django.utils.text import capfirst
from django_webix.utils.escape import escape_webix


def walk_items(item_list: list) -> Generator[tuple[Model, list | None], None, None]:
    item_iterator = iter(item_list)
    try:
        item = next(item_iterator)
        while True:
            try:
                next_item = next(item_iterator)
            except StopIteration:
                yield item, None
                break
            if isinstance(next_item, (list, tuple, types.GeneratorType)):
                try:
                    iter(next_item)
                except TypeError:  # pragma: no cover
                    pass
                else:
                    yield item, next_item
                    item = next(item_iterator)
                    continue  # pragma: no cover
            yield item, None
            item = next_item
    except StopIteration:
        pass


def tree_formatter(item_list: list) -> list[dict[str, str | list | bool]]:
    output = []
    for item, children in walk_items(item_list):
        # webix trees write #value# as HTML
        _data = {"value": escape_webix("{}: {}".format(capfirst(item._meta.verbose_name), force_str(item)))}
        if children:
            _data.update({"data": tree_formatter(children), "open": True})
        output.append(_data)
    return output


class NestedObjectsWithLimit(NestedObjects):
    """
    Collect related objects
    """

    exclude_models = None
    only_models = None

    def __init__(self, *args, **kwargs):
        self.exclude_models = kwargs.pop("exclude_models", None)
        self.only_models = kwargs.pop("only_models", None)
        if self.exclude_models is not None and self.only_models is not None:
            raise Exception("Set only one of exclude_models or only_models parameter")
        super().__init__(*args, **kwargs)

    def add_edge(self, source: Model | None, target: Model | None):
        if self.only_models is not None:
            if source is not None and source._meta.model not in self.only_models:
                return
            if target is None or target._meta.model not in self.only_models:
                return
        if self.exclude_models is not None:
            if source is not None and source._meta.model in self.exclude_models:
                return
            if target is None or target._meta.model in self.exclude_models:
                return
        super().add_edge(source, target)
