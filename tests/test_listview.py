import pytest

from tests.app_name.models import MyModel


@pytest.fixture
def mymodel_instance(db):
    return MyModel.objects.create(
        field="Test",
        email="test@test.it",
        floatfield=10.2,
        decimalfield=11.56,
        integerfield=5,
    )


@pytest.mark.django_db
def test_listview_placeholder(mymodel_instance):
    """Placeholder migrated from legacy tests_listview.py:test_TODO.

    Fixture is in place to extend with WebixListView smoke tests
    (datalist payload, filter merger, pagination).
    """
    assert MyModel.objects.count() == 1
