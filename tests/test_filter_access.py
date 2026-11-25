"""The filter builder endpoints describe the models: only an authenticated user reads them."""

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django_webix.contrib.filter.views import FilterConfigView

pytestmark = pytest.mark.django_db


@pytest.fixture
def filter_config(settings):
    settings.DJANGO_WEBIX_FILTER = {"models": {"app_name.book": {}}}
    return settings


def test_config_refuses_the_anonymous(rf, filter_config):
    """The fields and relations of a model are not given to an anonymous request"""
    request = rf.get("/")
    request.user = AnonymousUser()
    with pytest.raises(PermissionDenied):
        FilterConfigView().get(request, app_label="app_name", model_name="book")


def test_config_of_an_unknown_model_is_404(rf, filter_config):
    """An unknown model answers 404, not a server error that tells which models exist"""
    request = rf.get("/")
    request.user = User.objects.create_user(username="fa_u", password="x")
    with pytest.raises(Http404):
        FilterConfigView().get(request, app_label="app_name", model_name="nonexistent")
