"""Uploads the model of the warehouse, and removes the days that were simulated before.

desflow and PostgreSQL have to run: python load.py
"""

import asyncio

import database
import simulation


def main() -> None:
    """
    Prepare the services for the first question.

    Raises:
        SystemExit: PostgreSQL or the desflow server does not answer, or the server cannot
            read the model.
    """
    database.forget_days()
    try:
        asyncio.run(simulation.upload())
    except simulation.ServerError as error:
        raise SystemExit(str(error)) from error
    print("The warehouse is ready.")


if __name__ == "__main__":
    main()
