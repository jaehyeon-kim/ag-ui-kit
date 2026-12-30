"""Settings of the docs tests: they call no real model."""

from pydantic_ai import models

models.ALLOW_MODEL_REQUESTS = False
