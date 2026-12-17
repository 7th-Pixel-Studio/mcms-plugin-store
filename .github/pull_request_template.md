## Plugin

- Identifier and version:
- Repository and commit (full 40-character SHA):
- Folder in the repository (`path`, empty for the top):
- `sha256` (from `python scripts/check_index.py --digest <plugin folder>` or `manage.py mcms_plugins check`):

## Author checklist

- [ ] The commit is pushed to a public repository and will not be deleted.
- [ ] `plugin.json` has the identifier and version above.
- [ ] The folder holds only `plugin.json`, the files it declares, and README, LICENSE or CHANGELOG files.
- [ ] The plugin works on the current MCMS (installed with `manage.py mcms_plugins install`).
- [ ] The licence allows 7th Pixel Studio to list it.

Reviewers: follow [REVIEWING.md](../REVIEWING.md). Only members of the 7th Pixel Studio organisation may approve.
