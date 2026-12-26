# Rules for working in this repository

- Do not use em dashes in any file, commit message or document. Use a comma, colon, full stop or brackets.
- Do not add Claude as a co-author, and do not add session links to commits or pull requests.
- Make one meaningful commit at the end of each important phase, after its tests pass.
- Never commit `.env` or any API key. Never print the key.
- `geometry/` and `checks/` must never import `agents/` or `model_client/`.
- Every file starts with a docstring saying what it is for.
- Tests must run offline: `uv run pytest`.
