# Contributing to ag-ui-kit

This file is for people who change ag-ui-kit itself: the package, its tests and the documentation. To use ag-ui-kit, start with the [documentation](https://jaehyeon.me/ag-ui-kit/). For a change larger than a fix, open an issue first, so the design is agreed before the code is written. [ARCHITECTURE.md](ARCHITECTURE.md) shows how the parts fit together and what each folder holds.

## Set Up

ag-ui-kit uses [uv](https://docs.astral.sh/uv/). Clone the repository and install the package with every extra and the development tools:

```bash
git clone https://github.com/jaehyeon-kim/ag-ui-kit.git
cd ag-ui-kit
uv sync --all-extras
```

A plain `uv sync` removes the extras, and the tests of the channels then fail to import, so pass `--all-extras` to every `uv sync` and `uv run`. No test needs Docker, a model or the network. `tests/browser` needs [Google Chrome](https://www.google.com/chrome/). `tests/unit/test_web_scripts.py` runs the scripts of the web page in [Node](https://nodejs.org/), and is skipped without it. `tests/docs/test_frameworks.py` installs each agent framework in an environment of its own, so its first run downloads packages.

## Tests

```bash
uv run --all-extras pytest tests/unit tests/terminal tests/conformance -q -n auto  # the package
uv run --all-extras pytest tests/random -q -n logical                              # random actions and text
uv run --all-extras pytest tests/browser -q -n logical                             # the web chat in Google Chrome
uv run --all-extras pytest tests/docs -q -n auto                                   # pages, snippets, examples, skill and plugin
uvx pre-commit run --all-files                                                     # ruff, ruff format, mypy, whitespace, YAML
uv run --all-extras lint-imports                                                   # the import contract in pyproject.toml
bash scripts/install_checks/run.sh /tmp/installs                                   # the core and each extra, each installed alone
bash scripts/build_image.sh ag-ui-kit:test && python3 scripts/check_image.py ag-ui-kit:test  # the image, with Docker
DISABLE_MKDOCS_2_WARNING=true NO_MKDOCS_2_WARNING=1 uv run --all-extras mkdocs build --strict
uv run --all-extras mkdocs serve -a 127.0.0.1:8001                                 # docs at http://127.0.0.1:8001/ag-ui-kit/
```

Run the tests of the package in full once before you push or open a pull request. While fixing, run only the failed tests (`pytest --lf`) and the tests of the files you changed.

- **An interface** is tested with `ScriptedAgent`, and an agent of `examples/` with Pydantic AI's `FunctionModel`. No test calls a real model.
- **The web channel** is tested with NiceGUI's simulated user, and the terminal channel with Textual's `run_test`. Neither shows how a page looks, so also look at a change in a browser or a terminal.
- **A real browser** runs in `tests/browser`, for what a simulated one cannot show: the focus, the keys, two tabs, and whether each widget fits a narrow card. A test there also fails on an error in the console of the page or in the log of the server. Run these tests alone, because a browser test keeps an event loop open, and an async test in the same process then fails.
- **Random tests** in `tests/random` make up the order of the actions and the texts with [Hypothesis](https://hypothesis.readthedocs.io/). They make the same ones in each run. When one finds a fault, write its shortest case as a normal test too.
- **The streams** of `tests/conformance` come from the AG-UI repository and are never edited. `tests/conformance/README.md` names the commit.

## Rules

- **Both channels.** A widget, an option of the chat and a kind of item work on the web and in the terminal. `web.run`, `web.chat`, `terminal.run` and `terminal.ChatApp` take the same options, and `tests/unit/test_web.py` compares them.
- **Text is never code.** Text from an agent or a tool is set as text. In the browser it never becomes HTML, except Markdown, which NiceGUI sanitizes. In the terminal it is never markup and holds no control characters. A new place that shows text gets a test with hostile text.
- **Protocol.** `ag-ui-protocol` is pinned. Raise it together with the streams of the same release.
- **Extras.** `web`, `terminal`, `gallery` and `mcp` are optional, so import a toolkit only in its own folder or inside a command. `scripts/install_checks/` has a check for each extra.
- **Python modules.** Settings that more than one module uses go in `config.py`, with the reason for the value. Models go in `models/`, and names used only inside a module start with `_`.
- **Public API.** `tests/unit/public_api.txt` holds the signature of every public name. After a change on purpose, run `uv run --all-extras python scripts/public_api.py`, and describe a break in the Changelog.
- **Short functions.** Ruff refuses a function with a complexity above 10 (`C901`). Split a new one. The older ones are marked with `noqa: C901`, and a mark goes when its function is split.
- **Docstrings.** The first sentence says what a function does. `Args`, `Returns` and `Raises` follow. The docstring of a command is its help, so its lines have at most 72 characters. A comment gives a reason.
- **Errors.** A message names the file or the value, says what is wrong and what to do.
- **Examples.** A folder of `examples/` is an application of its own. It imports only its own files and the packages of its `requirements.txt`, and `src/ag_ui_kit/cli/examples.py` lists its files, so that `ag-ui-kit examples get` downloads it. `model.py` is the same in each. Together the examples use every widget, which `tests/docs/test_examples_widgets.py` checks.
- **Docs with every feature.** A feature carries its page, its example and its place in the skill. `tests/docs/test_feature_docs.py` reads every command, option, widget, extra and MCP tool from the code and fails on one without them.
- **Generated files follow the code.** Run `uv run --all-extras python scripts/gen_skill.py` after a change to `scripts/skill/`, a widget, a command, an example that the skill shows, or a public docstring. Every docs build runs `scripts/gen_pages.py`.

## Add a Widget

1. Write the model in the module of its group in `src/ag_ui_kit/models/`, such as `charts.py`, with a description of each field and an `EXAMPLE`. Add it to `Widget` in `card.py`.
2. Draw it in the module of the same name in `src/ag_ui_kit/web/cards/` and in `src/ag_ui_kit/terminal/cards/`, and add the function to the table `DRAW` of both.
3. Add its settings to `tests/unit/test_widgets.py`, which puts hostile text in each field in both channels. Test its keyboard and its name for a screen reader in `tests/unit/test_web_widgets.py` and `tests/terminal/test_card_widgets.py`.
4. Write its examples in `docs/snippets/widgets/<type>_widget.py`, with a section for each setting that changes the look, and add its page to `nav` in `mkdocs.yml`. The docstring of `scripts/widget_pages.py` explains the form of the file.
5. Take its pictures with `uv run --all-extras python scripts/still_pictures.py <type>`, and look at each of them.
6. Name the widget in `scripts/skill/SKILL.template.md`, and run `scripts/gen_skill.py` and `scripts/public_api.py`.

## Add a Channel

A channel is a subclass of `Channel` in `src/ag_ui_kit/channels/base.py`, in a folder of its own with an extra of its own. It draws an item, changes it in place, and turns what the user did into an `Interaction`. `ChannelCapabilities` states what the place can do: without `streams` or `edits`, `Delivery` leaves out those changes. Add the folder to the layers in `pyproject.toml` and to the drawing in `ARCHITECTURE.md`, and add a check to `scripts/install_checks/`.

## Write the Docs

- **Code blocks are copies of files.** A block labelled `title="examples/..."`, `title="docker/..."` or `title="docs/snippets/..."` matches that file, or the section of it that the label names. The file marks a section with `# --8<-- [start:name]` and `# --8<-- [end:name]`. Change the file, then copy it into the page.
- **Full Files.** A page that shows sections of a file ends with `## Full Files`, which holds each of these files complete. `uv run python scripts/full_files.py` writes this section, so run it after a change to a file or to a block of a page. Text between the heading and the first file is written by hand. A new guide gets the section by itself, and `pages()` in the script names the other pages.
- **Terminal chats.** A `text` block with the sign `┃` becomes a frame with the buttons Preview and Text, through `scripts/terminal_view.py`. It needs no mark.
- **Tabs.** `uv` stands before `pip`, and `Web` before `Terminal`, because a choice changes every set of tabs on the site. `tests/docs/test_tabs.py` lists the sets.
- **Menu.** The folder of a page is its place in the menu. A menu name is the title of its page and has at most 30 characters.
- **Addresses.** A released package can link to any page, so an address stays valid. When a page or a heading moves, add it to `scripts/moved_pages.py`. `tests/docs/addresses-0.5.0.json` lists the addresses of release 0.5.0, and a test opens each of them.
- **Command Line.** A page of `docs/cli/` holds `<!-- help: ag-ui-kit run -->` where the docs build writes the help of the command.
- **Python API.** A public name has one entry, `::: ag_ui_kit.<name>`, on a page of `docs/reference/api/`, and a row in the table of its Overview.
- **Code runs.** A test runs every file and compares its output with the page. `DOCS_OUTPUTS=<folder> uv run --all-extras pytest tests/docs` writes the output of each example into the folder, to bring a page up to date.
- **Pictures.** `scripts/still_pictures.py` takes those of the widgets and of the page Chat, in light and dark and in the terminal. It needs Google Chrome. A test fails when an example has changed since its picture. `scripts/moving_pictures.py` records the animations and takes the pictures in `docs/assets/images/`, apart from `widget-catalog.png`, which is taken by hand from a browser. Each diagram is a `.drawio` file with the image that `scripts/diagrams.py` exports from it.
- **Page size.** A page has at most 10 `##` headings and 15 headings below its title.
- **Writing.** Plain English for readers whose first language is not English. Headings are in title case and do not start with "The". No em or en dashes. Each Markdown paragraph is one line, never hard-wrapped.

## Pull Requests

Work on a branch from `main` and open a pull request against `main`. `checks.yml` runs the style and type checks, the import contract, the install checks, the tests on Python 3.11 to 3.14 and on Windows, the random tests and the browser tests on one version of Python, the strict docs build, the docs tests and the validation of the plugin. `image.yml` builds, scans and starts the Docker image. The check `checks-passed` of `pull-request.yml` needs all of them. A pull request merges only when it is up to date with `main`, so the merged code is the code that was checked. The merge starts `pipeline.yml`, which builds the docs in strict mode and deploys them. It runs no other test, because they would see the same code again. Describe each change of behaviour in the pull request, and add it to the Changelog (`docs/about/changelog.md`).

## Releases

The maintainer releases. These steps are written down so that each release is the same:

1. Set `version` in `pyproject.toml`, and add the release to `docs/about/changelog.md`. Write the version into the two files `compose.yaml` of `docs/snippets/run-in-docker` and `docs/snippets/gallery`, and into their pages `docs/server/docker.md` and `docs/server/gallery.md`, and run `uv run python scripts/full_files.py`. Run `uv lock`, then `uv run --all-extras python scripts/gen_skill.py`, which writes the version into the skill and into each plugin manifest.
2. When the instructions of the skill changed, evaluate it once, as `scripts/skill/evals/README.md` describes. A run costs money.
3. Run the three examples on both channels, each in an environment with its `requirements.txt` and the built wheel, with a real model and the services of `odctl up desflow-lite`.
4. Merge the pull request when `checks-passed` is green. The merge deploys the docs, as the minor version with the name `latest`, so wait until `pipeline.yml` is green too.
5. Tag the merge commit and publish the GitHub release, whose text is the section of the Changelog:

   ```bash
   git switch main && git pull
   python scripts/check_release.py v0.1.0
   python scripts/release_notes.py 0.1.0 > /tmp/notes.md
   git tag v0.1.0 && git push origin v0.1.0
   gh release create v0.1.0 --title v0.1.0 --notes-file /tmp/notes.md
   ```

   `publish.yml` runs on the published release. It checks that the tag, the version, the plugin manifests and the Changelog agree and that the tag is on `main`. Then it builds the package, tries the built wheel alone and with each extra, pushes the image to `ghcr.io/jaehyeon-kim/ag-ui-kit`, and uploads the wheel. It does not run `checks.yml` again. When it stops before the upload, delete the release and the tag, correct the mistake on `main`, and start again from this step.
6. Install the new version from PyPI in an empty environment, and open a chat with it:

   ```bash
   uv run --no-project --isolated --with "ag-ui-kit[all]==0.1.0" ag-ui-kit --version
   uv run --no-project --isolated --with "ag-ui-kit[all]==0.1.0" ag-ui-kit run http://127.0.0.1:8000/
   ```

   Then install the plugin from GitHub in one of its tools, with the lines of the README.

### Repository Settings

These settings are made once, by the owner, in this order. The branch rule, the docs site and private reports need a public repository on a free account:

```bash
R=repos/jaehyeon-kim/ag-ui-kit

# Anyone can read the repository and its whole history from here on
gh repo edit jaehyeon-kim/ag-ui-kit --visibility public --accept-visibility-change-consequences

# A pull request merges only with checks-passed, on a branch that is up to date with main
gh api -X PUT "$R/branches/main/protection" --input - <<'JSON'
{"required_status_checks": {"strict": true, "contexts": ["checks-passed"]},
 "enforce_admins": null, "required_pull_request_reviews": null, "restrictions": null}
JSON

# SECURITY.md asks for private reports
gh api -X PUT "$R/private-vulnerability-reporting"

# The environment that publish.yml uploads from
gh api -X PUT "$R/environments/pypi"

# The docs site, after the first run of pipeline.yml on main has made the branch gh-pages
gh api -X POST "$R/pages" --input - <<'JSON'
{"source": {"branch": "gh-pages", "path": "/"}}
JSON
```

GitHub makes the package of the image private when the first release pushes it. Open its settings on GitHub once and make it public, or nobody can pull it without a login.

PyPI's Trusted Publisher has no command. Sign in to PyPI, open **Publishing** in the sidebar of your account, and add a pending publisher for GitHub with these values: project `ag-ui-kit`, owner `jaehyeon-kim`, repository `ag-ui-kit`, workflow `publish.yml`, environment `pypi`. It does not reserve the name, so add it shortly before the first release.
