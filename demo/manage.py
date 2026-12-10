#!/usr/bin/env python
"""Command line of the django-webix demo"""

import os
import sys


def main() -> None:
    """Runs a Django command with the settings of the demo"""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "demo_project.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
