"""Production WSGI entry point.

Loads or builds the persisted signatures once at import, then exposes the Flask
application for a WSGI server:

    gunicorn --preload --workers 4 --bind 127.0.0.1:8000 wsgi:application

``--preload`` imports this module in the master process before forking, so the
signature cache is built once and shared copy-on-write across workers. Without
it each worker loads the persisted artifact independently (still correct, just
repeated work).
"""

from dtbid import kb, signatures
from dtbid.app import create_app

for _unit in kb.groups():
    signatures.load_or_build(kb.families(_unit))

application = create_app()
