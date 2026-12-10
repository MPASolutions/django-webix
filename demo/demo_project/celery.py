"""The Celery app the commands manager registers its task on.

The demo has no broker and no worker: task_always_eager runs every task inside the request that sends it.
A project with a worker drops that line and configures its broker.
"""

from celery import Celery

app = Celery("demo_project")
app.conf.task_always_eager = True
