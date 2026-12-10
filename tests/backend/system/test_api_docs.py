"""What the app serves in each environment."""

import json
import os
import subprocess
import sys

PROBE = """
import json
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
paths = ["/docs", "/sdoc", "/api/v1/openapi.json", "/api/v1/private/ping", "/api/v1/utils/health-check"]
print(json.dumps([client.get(path).status_code for path in paths]))
"""


def statuses(**env):
    """Import the app in a process of its own, because it reads its settings once."""
    run = subprocess.run(
        [sys.executable, "-c", PROBE],
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(sys.path),
            "SECRET_KEY": "k" * 32,
            "FIRST_SUPERUSER_PASSWORD": "a-password-of-my-own",
            **env,
        },
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_production_serves_neither_docs_nor_private_routes():
    assert statuses(ENVIRONMENT="production", EXPOSE_API_DOCS="false") == [404, 404, 404, 404, 200]


def test_exposing_the_docs_does_not_expose_the_private_routes():
    assert statuses(ENVIRONMENT="production", EXPOSE_API_DOCS="true") == [200, 200, 200, 404, 200]


def test_local_serves_everything():
    assert statuses(ENVIRONMENT="local", EXPOSE_API_DOCS="false") == [200, 200, 200, 200, 200]
