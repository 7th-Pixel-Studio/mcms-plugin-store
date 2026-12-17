# Reviewing a plugin release

A release in `index.json` is a promise to every MCMS site that installs it:
these exact files were read and found safe. MCMS installs a store plugin only
when the downloaded files have the listed digest, and it loads a store
plugin's editor scripts without asking (they run with the admin's session).
So review the files at the pinned commit, not the repository's current state.

## Before reading the code

1. The commit is a full 40-character SHA in a **public** repository.
2. CI passes: the structure is valid, and the files at the commit have the
   listed identifier, version and `sha256`.
3. The `path` points at the plugin's folder, and the folder holds only
   `plugin.json`, its declared files and README, LICENSE or CHANGELOG files.
4. The licence allows us to list it.

## Reading the code (every declared file)

Scripts (`js/`, `editor/js/`) must not:

- load code from elsewhere: no `<script>` injection, `import()` of remote URLs,
  `eval`, `new Function`, `setTimeout` with a string, or remote `importScripts`;
- send data anywhere: no `fetch`/`XMLHttpRequest`/`sendBeacon`/WebSocket to
  hosts other than the site itself, and no tracking;
- read or change things they do not need: cookies, `localStorage` of other
  features, the admin's CSRF token (except to call MCMS's own endpoints, in
  editor scripts that need to), or `window.MCMS_EDITOR` beyond what the
  feature needs;
- be minified or obfuscated beyond reading (ask for the source).

Editor scripts additionally: only touch the editor through the documented
globals (`window.MCMS_EDITOR`, `window.ObjectEditor`, `window.MCMSEventConsole`).

Styles (`css/`, `editor/css/`) must not load remote resources (`@import` or
`url()` to other hosts) and must be scoped to the plugin's own classes.

Templates (`templates/`) are MCMS templates (JSON): check that they do not
put scripts or remote resources into attributes or text.

## Approving

- Approve only if you are a member of the 7th Pixel Studio organisation and
  have read every declared file.
- Optionally record yourself in the release (`reviewed_by`, `reviewed_on`).
- A new version is a new review: add a new release, never change an existing
  one's commit or `sha256`.

## Removing a release

If a listed release turns out to be unsafe, remove it from `index.json` at
once and open an issue. Sites keep what they installed, so also announce it.
