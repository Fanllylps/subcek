# Contributing to subcek

A small subtitle example is the most useful way to report a problem. Make one up, especially if the original belongs to a client.

1. Include two or three cues, the command you used, what you saw, and what you expected. Include your Python version.
2. For a code change, add a test reproducing the problem. Keep the runtime dependency-free and preserve input files.
3. Run `python -m unittest discover -s tests -v` from the checkout. Mention the cases you tried in your PR.

Reading speed and width depend on the audience. Please describe the use case when suggesting different defaults.

If someone wrote code or tests with you, agree on credit with them before committing. Use their preferred GitHub identity and [GitHub's co-author instructions](https://docs.github.com/en/pull-requests/committing-changes-to-your-project/creating-and-editing-commits/creating-a-commit-with-multiple-authors). A GitHub noreply address keeps personal email private.

## Test the installed command

Build from the checkout with `python -m pip wheel --no-deps --wheel-dir dist .`. Install that wheel into a fresh virtual environment and change to a directory outside the checkout. Run `subcek --help` and check both sample files by absolute path. The ready sample should exit with 0 and the overlapping sample with 1.
