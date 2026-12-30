"""A chat that sends each rating to the trace of the answer in Langfuse."""

from langfuse import get_client

from ag_ui_kit import web

# --8<-- [start:rating]
langfuse = get_client()


def rated(message, session):
    """Add the rating and its comment to the trace of the run that wrote the answer."""
    langfuse.create_score(
        trace_id=langfuse.create_trace_id(seed=message.run_id),
        name="user-rating",
        value={"up": "good", "down": "bad", None: "taken back"}[message.rating],
        data_type="CATEGORICAL",
        comment=message.comment or None,
        # The same id and time let a later rating replace the earlier one
        score_id=f"rating-{message.id}",
        timestamp=message.time,
    )


if __name__ in {"__main__", "__mp_main__"}:
    web.run("http://127.0.0.1:8000", title="Shop Assistant", on_rating=rated)
# --8<-- [end:rating]
