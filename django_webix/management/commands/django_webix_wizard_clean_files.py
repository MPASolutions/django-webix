from datetime import timedelta

from django.conf import settings
from django.core.files.storage import storages
from django.core.management.base import BaseCommand, CommandParser
from django.utils import timezone
from django_webix.views.generic.wizard import RUN_ACTIVITY_REFRESH


class Command(BaseCommand):
    """
    python manage.py django_webix_wizard_clean_files [--older-than <seconds>] [--storage <alias>]

    A wizard that saves at the end keeps the uploaded files in django_webix_wizard/<run>/ of the storage until
    Finish. A run left without Finish leaves its files there: when the newest file of a run, or its activity file
    written again by the requests of the run, is older than the life of the session that cites it, nobody can finish
    the run any more. The default limit adds the delay with which the activity file is written again.
    """

    help = "Delete the files of the wizard runs left without Finish"

    def add_arguments(self, parser: CommandParser) -> None:
        """Age of the runs to delete"""
        parser.add_argument(
            "--older-than",
            type=int,
            default=settings.SESSION_COOKIE_AGE + settings.SESSION_COOKIE_AGE // RUN_ACTIVITY_REFRESH,
            help="Age in seconds of the newest file of a run to delete it (default SESSION_COOKIE_AGE plus a tenth)",
        )
        parser.add_argument(
            "--storage",
            default="default",
            help="Alias in STORAGES of the file_storage of the wizards (default: default)",
        )

    def handle(self, *args, **options) -> None:
        """Deletes the runs whose newest file is older than the limit and prints how many"""
        limit = timezone.now() - timedelta(seconds=options["older_than"])
        storage = storages[options["storage"]]
        deleted = 0
        kept = 0
        # a bucket has no folders to test with exists(): an empty listing is the same as a missing folder
        try:
            runs, files = storage.listdir("django_webix_wizard")
        except FileNotFoundError:
            runs = []
        for run in runs:
            run_files, paths = storage.listdir(f"django_webix_wizard/{run}")
            paths = [f"django_webix_wizard/{run}/{name}" for name in paths]
            newest = None
            for path in paths:
                modified = storage.get_modified_time(path)
                if newest is None or modified > newest:
                    newest = modified
            if newest is not None and newest > limit:
                kept += 1
                continue
            for path in paths:
                storage.delete(path)
            # a file system storage keeps the empty folder, a bucket has no folders
            if storage.exists(f"django_webix_wizard/{run}"):
                storage.delete(f"django_webix_wizard/{run}")
            deleted += 1
        self.stdout.write(f"Deleted runs: {deleted}, kept runs: {kept}")
