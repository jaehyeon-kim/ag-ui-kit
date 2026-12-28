"""Settings of the docs tests: they import `examples` and call no real model."""

import sys

from docs_helpers import REPO
from pydantic_ai import models

sys.path.insert(0, str(REPO))
models.ALLOW_MODEL_REQUESTS = False
