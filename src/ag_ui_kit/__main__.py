"""Runs the command as `python -m ag_ui_kit`, where the script `ag-ui-kit` is not on the path."""

from ag_ui_kit.cli import app

if __name__ == "__main__":
    app(prog_name="ag-ui-kit")
