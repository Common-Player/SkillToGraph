# Writing guide

## Write an upgrade guide

Name the old behavior, the new behavior, and the exact action required before upgrading.
Use a before-and-after example only when the commit or supplied documentation supports it.
If the replacement is unknown, mark the migration step as unconfirmed and ask for details.

> The CLI now reads `app.toml` by default. Rename `config.toml` to `app.toml` before starting the new version. (`1ca34b2`)

## Pick a highlight

Lead with a concrete user task. Prefer a change that unblocks a common workflow.
Keep the opening to one sentence. Avoid unsupported numbers and internal implementation details.

> You can now resume interrupted uploads without selecting the file again. (`6ee5f77`)
