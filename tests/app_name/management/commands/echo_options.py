from django.core.management.base import BaseCommand


class Command(BaseCommand):
    """
    python manage.py echo_options [names ...] [--days DAYS] [--flag]
    """

    help = "Writes the arguments it receives, for the tests of the commands manager"

    def add_arguments(self, parser):
        """A positional argument, an option with a short alias and a flag"""

        parser.add_argument("names", nargs="*")
        parser.add_argument("-d", "--days", type=int)
        parser.add_argument("--flag", action="store_true")

    def handle(self, *args, **options):
        """Writes the values received"""

        self.stdout.write(
            f"names={options['names']} days={options['days']} flag={options['flag']} verbosity={options['verbosity']}"
        )
