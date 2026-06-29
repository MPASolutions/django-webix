"""Coverage push for utils/layers + contrib/admin/decorators."""

import pytest

from django_webix.contrib.admin import ModelWebixAdmin
from django_webix.contrib.admin.decorators import register
from django_webix.contrib.admin.sites import AdminWebixSite
from django_webix.utils.layers import (
    geo_field_classes,
    get_layers,
    get_model_geo_field_names,
)
from tests.app_name.models import Author, Book


class TestGeoFieldClasses:
    def test_registry_contains_all_geometry_types(self):
        assert "POINT" in geo_field_classes
        assert "MULTIPOLYGON" in geo_field_classes
        assert "GEOMETRY" in geo_field_classes


@pytest.mark.django_db
class TestGetModelGeoFieldNames:
    def test_no_geo_fields_returns_empty(self):
        names = get_model_geo_field_names(Book)
        assert names == []

    def test_no_geo_fields_author(self):
        names = get_model_geo_field_names(Author)
        assert names == []


class TestGetLayers:
    def test_no_qxs_installed_returns_empty(self):
        # qxs/django_webix_leaflet not installed in testproject → empty
        result = get_layers(Book)
        assert result == []

    def test_with_none_model_returns_empty(self):
        result = get_layers(None)
        assert result == []

    def test_with_qxs_layers_and_no_apps_returns_empty(self):
        result = get_layers(Book, qxs_layers=["layer1"])
        assert result == []


@pytest.mark.django_db
class TestRegisterDecorator:
    def test_register_decorates_admin_class(self):
        site = AdminWebixSite(name="dec_t1")

        @register(Author, site=site)
        class AuthorAdmin(ModelWebixAdmin):
            list_display = ["name"]

        assert site.is_registered(Author)

    def test_register_without_models_raises(self):
        site = AdminWebixSite(name="dec_t2")

        with pytest.raises(ValueError, match="At least one model"):

            @register(site=site)
            class EmptyAdmin(ModelWebixAdmin):
                pass

    def test_register_non_admin_subclass_raises(self):
        site = AdminWebixSite(name="dec_t3")

        with pytest.raises(ValueError, match="ModelAdmin"):

            @register(Author, site=site)
            class BadAdmin:
                pass

    def test_register_with_bad_site_raises(self):
        with pytest.raises(ValueError, match="AdminSite"):

            @register(Author, site="not_a_site")
            class BadSiteAdmin(ModelWebixAdmin):
                pass

    def test_register_with_prefix(self):
        site = AdminWebixSite(name="dec_t4")

        @register(Author, site=site, prefix="P")
        class PrefixAdmin(ModelWebixAdmin):
            pass

        assert site.is_registered(Author, prefix="P")

    def test_register_uses_default_site_when_no_site(self):
        # Avoid polluting default site: try register and unregister immediately
        from django_webix.contrib.admin.sites import site as default_site

        # Use a model not yet registered on default_site
        if not default_site.is_registered(Book):
            @register(Book)
            class TempAdmin(ModelWebixAdmin):
                pass

            assert default_site.is_registered(Book)
            default_site.unregister(Book)
