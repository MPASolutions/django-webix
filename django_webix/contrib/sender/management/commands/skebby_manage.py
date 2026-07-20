import time
from typing import TYPE_CHECKING

from django.core.management import BaseCommand

if TYPE_CHECKING:
    from argparse import ArgumentParser
from django_webix.contrib.sender.send_methods.skebby.tasks import check_state_history


class Command(BaseCommand):
    help = "Skebby manage command"

    def add_arguments(self, parser: "ArgumentParser"):
        subparsers = parser.add_subparsers(title="actions", dest="action", required=True)

        # Check history state
        check_state = subparsers.add_parser("check-state")
        check_state.add_argument("--all-sender-name", action="store_true")
        check_state.add_argument("--days", type=int, default=None, help="Check only messages of the last N days")

    def handle(self, *args, **options):
        if options.get("action") == "check-state":
            start_time = time.time()
            self.stdout.write("Check unknown status messages from Skebby history")
            results = check_state_history(same_sender_name=not options["all_sender_name"], days=options.get("days"))
            for error in results.get("errors", []):
                self.stdout.write(self.style.WARNING("Error ({username}): {status}".format(**error)))
            if "remaining" in results:
                self.stdout.write("Remaining: {}".format(results["remaining"]))
            self.stdout.write("--- %s seconds ---" % (time.time() - start_time))
