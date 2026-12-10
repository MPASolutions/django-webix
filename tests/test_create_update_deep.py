"""Coverage push for views/generic/create_update.

Targets:
- get_form_class transformation paths
- get_template_style branches (standard/tabs/monotabs/invalid → ImproperlyConfigured)
- is_enable_button_* + get_success_url branches (_addanother, _continue, list, None)
- form_save with FileField clean
- prepare_warnings
- forms_valid warning flow rendering the warnings template
- forms_valid validate_unique_together ValidationError path
- get_model_copy_fields, get_inlines_copy_fields, get_initial with pk_copy
- get_initial_inlines with pk_copy
- dispatch SEND_INITIAL_DATA bypass POST→GET
- response_invalid
"""

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.forms import inlineformset_factory
from django.urls import reverse
from model_bakery import baker
from tests.app_name.forms import BookForm, ChapterInline, ReviewInline
from tests.app_name.models import Author, Book
from tests.app_name.views import BookCreateView, BookCreateWithInlinesView, BookUpdateView


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="Calvino")


@pytest.fixture
def book_inst(db, author):
    return Book.objects.create(title="X", author=author, isbn="abc")


@pytest.fixture
def auth_client(db, client):
    u = User.objects.create_user(username="cu1", password="x")
    client.force_login(u)
    return client


def _bind_view(view_class, request, **extra):
    v = view_class()
    v.request = request
    v.kwargs = {}
    for k, val in extra.items():
        setattr(v, k, val)
    return v


@pytest.mark.django_db
class TestGetFormClass:
    def test_get_form_class_keeps_webix_subclass(self, author, rf):
        request = rf.get("/")
        request.user = User.objects.create_user(username="gfc1", password="x")
        v = _bind_view(BookCreateView, request)
        v.object = None
        form_class = v.get_form_class()
        # BookForm already inherits WebixModelForm; no transform needed
        assert form_class is BookForm


@pytest.mark.django_db
class TestTemplateStyle:
    def test_default_standard(self, rf):
        v = BookCreateView()
        v.request = rf.get("/")
        assert v.get_template_style() == "standard"

    def test_tabs(self, rf):
        v = BookCreateView()
        v.template_style = "tabs"
        v.request = rf.get("/")
        assert v.get_template_style() == "tabs"

    def test_monotabs(self, rf):
        v = BookCreateView()
        v.template_style = "monotabs"
        v.request = rf.get("/")
        assert v.get_template_style() == "monotabs"

    def test_invalid_raises(self, rf):
        v = BookCreateView()
        v.template_style = "garbage"
        v.request = rf.get("/")
        with pytest.raises(ImproperlyConfigured):
            v.get_template_style()


@pytest.mark.django_db
class TestSuccessUrlBranches:
    def test_explicit_success_url(self, rf):
        v = BookCreateView()
        v.request = rf.get("/")
        v.success_url = "/done/"
        assert v.get_success_url() == "/done/"

    def test_addanother_branch(self, rf, book_inst):
        request = rf.get("/?_addanother=1")
        v = BookCreateView()
        v.url_using_namespace = True
        v.request = request
        v.object = book_inst
        url = v.get_success_url()
        # _addanother → get_url_create()
        assert url is not None and "create" in url

    def test_continue_branch(self, rf, book_inst):
        request = rf.get("/?_continue=1")
        v = BookUpdateView()
        v.url_using_namespace = True
        v.request = request
        v.object = book_inst
        url = v.get_success_url()
        # _continue → get_url_update(obj=self.object)
        assert url is not None and str(book_inst.pk) in url

    def test_list_url_default_with_query(self, rf, book_inst):
        request = rf.get("/?foo=bar")
        v = BookCreateView()
        v.url_using_namespace = True
        v.request = request
        v.object = book_inst
        url = v.get_success_url()
        # → get_url_list() + "?full_state" (or "&full_state" if ?)
        assert url is not None
        assert "full_state" in url


@pytest.mark.django_db
class TestButtonsEnabled:
    def test_is_enable_button_save_continue_false_when_no_url(self, rf):
        v = BookCreateView()
        v.request = rf.get("/")
        v.object = None
        # Without an object _continue url is None
        assert v.is_enable_button_save_continue(request=v.request) is False

    def test_is_enable_button_save_addanother_true_for_create(self, rf):
        v = BookCreateView()
        v.url_using_namespace = True
        v.request = rf.get("/")
        v.object = None
        assert v.is_enable_button_save_addanother(request=v.request) is True

    def test_is_enable_button_save_addanother_false_when_no_url(self, rf):
        # Default url_using_namespace=False → URL pattern not registered → False
        v = BookCreateView()
        v.request = rf.get("/")
        v.object = None
        assert v.is_enable_button_save_addanother(request=v.request) is False

    def test_is_enable_button_save_gotolist_default_true(self, rf):
        v = BookCreateView()
        v.request = rf.get("/")
        assert v.is_enable_button_save_gotolist(request=v.request) is True

    def test_is_enable_button_reload_default_true(self, rf):
        v = BookCreateView()
        v.request = rf.get("/")
        assert v.is_enable_button_reload(request=v.request) is True

    def test_is_errors_on_popup_default_false(self, rf):
        v = BookCreateView()
        v.request = rf.get("/")
        assert v.is_errors_on_popup(request=v.request) is False


@pytest.mark.django_db
class TestFormSaveFileFieldClean:
    def test_form_save_clears_file_when_clean_flag(self, rf, author):
        request = rf.post("/", {"title": "FS", "author": author.pk, "isbn": "fs-1", "cover_clean": "1"})
        request.user = AnonymousUser()
        v = BookCreateView()
        v.request = request
        v.object = None
        v.kwargs = {}
        # build the form directly
        form = BookForm(
            data={"title": "FS", "author": author.pk, "isbn": "fs-1", "cover_clean": "1"},
            request=request,
        )
        assert form.is_valid()
        v.form_save(form)
        v.object.refresh_from_db()
        assert not v.object.cover

    def test_form_save_keeps_file_without_clean_flag(self, rf, author):
        cover = SimpleUploadedFile("c.txt", b"data", content_type="text/plain")
        request = rf.post("/", {"title": "FK", "author": author.pk, "isbn": "fk-1"}, format="multipart")
        request.user = AnonymousUser()
        v = BookCreateView()
        v.request = request
        v.object = None
        v.kwargs = {}
        form = BookForm(
            data={"title": "FK", "author": author.pk, "isbn": "fk-1"},
            files={"cover": cover},
            request=request,
        )
        assert form.is_valid()
        v.form_save(form)
        v.object.refresh_from_db()
        assert v.object.cover.name

    def test_form_save_ignores_clean_flag_of_a_field_that_is_not_a_file(self, rf, author):
        """Only file fields are emptied by the <field>_clean flag the page sends"""
        data = {
            "title": "NF",
            "author": author.pk,
            "isbn": "nf-1",
            "published_year": "1957",
            "published_year_clean": "1",
        }
        request = rf.post("/", data)
        request.user = AnonymousUser()
        v = BookCreateView()
        v.request = request
        v.object = None
        v.kwargs = {}
        form = BookForm(data=data, request=request)
        assert form.is_valid()
        v.form_save(form)
        v.object.refresh_from_db()
        assert v.object.published_year == 1957

    def test_inline_files_clean_clears_only_file_fields(self, author):
        """Same rule on the inline rows: the file is emptied, the number is kept"""
        book = Book.objects.create(
            title="IC", author=author, isbn="ic-1", published_year=1957, cover=SimpleUploadedFile("c.txt", b"data")
        )
        formset_class = inlineformset_factory(
            Author, Book, fields=["title", "isbn", "published_year", "cover"], extra=0
        )
        data = {
            "books-TOTAL_FORMS": "1",
            "books-INITIAL_FORMS": "1",
            "books-0-id": book.pk,
            "books-0-title": "IC",
            "books-0-isbn": "ic-1",
            "books-0-published_year": "1957",
            "books-0-published_year_clean": "1",
            "books-0-cover_clean": "1",
        }
        formset = formset_class(data=data, instance=author)
        assert formset.is_valid()
        BookCreateView().inline_files_clean(formset)
        book.refresh_from_db()
        assert not book.cover
        assert book.published_year == 1957


@pytest.mark.django_db
class TestPrepareWarnings:
    def test_prepare_warnings_uses_form_field_label(self, rf, author):
        request = rf.post("/")
        request.user = AnonymousUser()
        form = BookForm(data={"title": "PW", "author": author.pk, "isbn": "pw-1"}, request=request)
        form.is_valid()
        v = BookCreateView()
        v.request = request
        warnings = [("title", "Custom warning")]
        prepared = v.prepare_warnings(form=form, inlines=[], warnings=warnings)
        assert prepared[0]["message"] == "Custom warning"
        # label resolved from form.fields["title"].label
        assert prepared[0]["label"] == form.fields["title"].label

    def test_prepare_warnings_passthrough_unknown_label(self, rf, author):
        request = rf.post("/")
        request.user = AnonymousUser()
        form = BookForm(data={"title": "PW2", "author": author.pk, "isbn": "pw-2"}, request=request)
        form.is_valid()
        v = BookCreateView()
        v.request = request
        warnings = [("Unknown", "Msg")]
        prepared = v.prepare_warnings(form=form, inlines=[], warnings=warnings)
        # When label not in form.fields, it stays as-is
        assert prepared[0]["label"] == "Unknown"


@pytest.mark.django_db
class TestGetCopyFields:
    def test_get_model_copy_fields_from_form_meta(self, rf):
        v = BookCreateView()
        v.request = rf.get("/")
        v.object = None
        fields = v.get_model_copy_fields()
        assert "title" in fields and "author" in fields

    def test_get_model_copy_fields_override(self, rf):
        v = BookCreateView()
        v.request = rf.get("/")
        v.model_copy_fields = ["title"]
        assert v.get_model_copy_fields() == ["title"]

    def test_get_inlines_copy_fields_default(self, rf):
        v = BookCreateWithInlinesView()
        v.request = rf.get("/")
        v.object = None
        out = v.get_inlines_copy_fields()
        # keys are inline classes, values are field lists
        assert ChapterInline in out
        assert ReviewInline in out


@pytest.mark.django_db
class TestGetInitialPkCopy:
    def test_get_initial_with_pk_copy(self, rf, book_inst):
        request = rf.get(f"/?pk_copy={book_inst.pk}")
        request.user = AnonymousUser()
        v = BookCreateView()
        v.request = request
        v.kwargs = {}
        v.object = None
        initial = v.get_initial()
        assert initial.get("title") == "X"
        # pk should not be in copied fields
        assert "id" not in initial

    def test_get_initial_with_send_initial_data(self, rf):
        request = rf.get("/")
        request.user = AnonymousUser()
        v = BookCreateView()
        v.request = request
        v.send_initial_data = {"title": "Predef"}
        initial = v.get_initial()
        assert initial.get("title") == "Predef"

    def test_get_initial_empty_default(self, rf):
        request = rf.get("/")
        request.user = AnonymousUser()
        v = BookCreateView()
        v.request = request
        assert v.get_initial() == {}

    def test_get_initial_inlines_with_pk_copy(self, rf, author, book_inst):
        baker.make("app_name.Chapter", book=book_inst, number=1, title="C1")
        baker.make("app_name.Chapter", book=book_inst, number=2, title="C2")
        request = rf.get(f"/?pk_copy={book_inst.pk}")
        request.user = AnonymousUser()
        v = BookCreateWithInlinesView()
        v.request = request
        v.kwargs = {}
        v.object = None
        initial_inlines = v.get_initial_inlines()
        assert ChapterInline in initial_inlines
        assert len(initial_inlines[ChapterInline]) == 2


@pytest.mark.django_db
class TestDispatchSendInitialData:
    def test_send_initial_data_post_converts_to_get(self, auth_client, author):
        url = reverse("app_name:book.create")
        response = auth_client.post(
            url,
            {"SEND_INITIAL_DATA": "1", "title": "FromPost", "author": author.pk, "isbn": "sid-1"},
        )
        # Should bypass POST → render form (200), not redirect
        assert response.status_code == 200

    def test_send_initial_data_get(self, auth_client):
        url = reverse("app_name:book.create")
        response = auth_client.get(url, {"SEND_INITIAL_DATA": "1", "title": "Init"})
        assert response.status_code == 200


@pytest.mark.django_db
class TestCreateUpdateViaHTTP:
    def test_get_create_form(self, auth_client):
        url = reverse("app_name:book.create")
        response = auth_client.get(url)
        assert response.status_code == 200

    def test_post_create_valid(self, auth_client, author):
        url = reverse("app_name:book.create")
        response = auth_client.post(
            url, {"title": "Posted", "author": author.pk, "isbn": "p-1", "published_year": 2020}
        )
        assert response.status_code in (200, 302)
        assert Book.objects.filter(isbn="p-1").exists()

    def test_post_create_invalid_returns_form(self, auth_client):
        url = reverse("app_name:book.create")
        response = auth_client.post(url, {"title": ""})  # missing required fields
        assert response.status_code == 200

    def test_get_update_form(self, auth_client, book_inst):
        url = reverse("app_name:book.update", args=[book_inst.pk])
        response = auth_client.get(url)
        assert response.status_code == 200

    def test_post_update_valid(self, auth_client, book_inst):
        url = reverse("app_name:book.update", args=[book_inst.pk])
        response = auth_client.post(
            url, {"title": "UpdatedTitle", "author": book_inst.author.pk, "isbn": book_inst.isbn}
        )
        assert response.status_code in (200, 302)
        book_inst.refresh_from_db()
        assert book_inst.title == "UpdatedTitle"


@pytest.mark.django_db
class TestPermissionDenied:
    def test_create_view_no_view_permission_get(self, rf, author):
        request = rf.get("/")
        request.user = AnonymousUser()
        from django.core.exceptions import PermissionDenied

        v = BookCreateView()
        v.request = request
        v.kwargs = {}
        v.has_view_permission = lambda request: False
        with pytest.raises(PermissionDenied):
            v.dispatch(request)

    def test_create_view_no_add_permission_post(self, rf, author):
        request = rf.post("/", {"title": "NA", "author": author.pk, "isbn": "na-1"})
        request.user = AnonymousUser()
        from django.core.exceptions import PermissionDenied

        v = BookCreateView()
        v.request = request
        v.kwargs = {}
        v.has_add_permission = lambda request: False
        with pytest.raises(PermissionDenied):
            v.dispatch(request)

    def test_update_view_no_change_permission_post(self, rf, book_inst):
        request = rf.post("/", {"title": "X"})
        request.user = AnonymousUser()
        from django.core.exceptions import PermissionDenied

        v = BookUpdateView()
        v.request = request
        v.kwargs = {"pk": book_inst.pk}
        v.has_change_permission = lambda request, obj=None: False
        with pytest.raises(PermissionDenied):
            v.dispatch(request, pk=book_inst.pk)


@pytest.mark.django_db
class TestValidateUniqueTogether:
    def test_create_validate_unique_no_object(self, rf, author):
        # When form.instance.validate_unique succeeds, no exception
        request = rf.post("/")
        request.user = AnonymousUser()
        v = BookCreateView()
        v.request = request
        v.object = None
        form = BookForm(data={"title": "VU", "author": author.pk, "isbn": "vu-1"}, request=request)
        assert form.is_valid()
        v.validate_unique_together(form=form, inlines=[], exclude=None)

    def test_update_validate_unique_with_object(self, rf, book_inst):
        request = rf.post("/")
        request.user = AnonymousUser()
        v = BookUpdateView()
        v.request = request
        v.object = book_inst
        form = BookForm(
            data={"title": "VU2", "author": book_inst.author.pk, "isbn": "vu-2"},
            instance=book_inst,
            request=request,
        )
        assert form.is_valid()
        v.validate_unique_together(form=form, inlines=[], exclude=None)
