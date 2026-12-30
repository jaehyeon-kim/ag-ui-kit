"""How many examples Hypothesis makes up for each random test."""

from hypothesis import settings

# The same examples in every run, so a pull request never fails by chance
settings.register_profile(
    "same", deadline=None, derandomize=True, database=None, max_examples=1500
)
settings.load_profile("same")
