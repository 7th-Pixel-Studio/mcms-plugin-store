# MCMS plugin store

The list of reviewed plugins that [django-mcms](https://github.com/7th-Pixel-Studio/django-mcms)
sites can install from **MCMS Plugins › Plugins › Plugin store** in the admin, or with
`manage.py mcms_plugins install-store <identifier>`.

MCMS reads [`index.json`](index.json) from this repository's `main` branch
(`MCMS_PLUGIN_STORE_URL`). Each release pins a plugin's repository, the
**exact commit** that was reviewed, the plugin's folder in it, and the
**digest** of its files:

```json
{
  "format": 1,
  "plugins": [
    {
      "identifier": "contact_form",
      "name": "Contact form",
      "description": "A contact form section with validation messages.",
      "author": "Someone",
      "homepage": "https://github.com/someone/mcms-contact-form",
      "releases": [
        {
          "version": "1.0.0",
          "repository": "someone/mcms-contact-form",
          "commit": "0123456789abcdef0123456789abcdef01234567",
          "path": "",
          "sha256": "…64 hex digits…",
          "reviewed_by": "reviewer-login",
          "reviewed_on": "2026-12-17"
        }
      ]
    }
  ]
}
```

MCMS downloads `https://codeload.github.com/<repository>/zip/<commit>`, runs
its usual package checks, and installs the plugin only if its identifier,
version and digest match. A change to the plugin's repository after the
review therefore cannot reach any site.

## Listing a plugin

1. Put the plugin in a public GitHub repository (at the top, or in a folder).
   See the [plugin format](https://github.com/7th-Pixel-Studio/django-mcms/blob/main/docs/Packages/plugins.md).
2. Compute the digest of the plugin folder at the commit you want listed:

   ```bash
   python scripts/check_index.py --digest path/to/plugin
   # or, in an MCMS project:
   python manage.py mcms_plugins check path/to/plugin.zip
   ```
3. Open a pull request adding the plugin (or a new release) to `index.json`.
   CI checks the structure and downloads the commit to verify the digest.
4. A member of the 7th Pixel Studio organisation reviews the files
   ([REVIEWING.md](REVIEWING.md)) and approves. Only then is it merged.

Releases are never edited: a new version is a new release, reviewed again.

## Repository settings (for the organisation)

- Protect `main`: pull requests only, CI must pass, **review from Code Owners
  required**, no force pushes.
- Create the team `plugin-reviewers` (see [CODEOWNERS](.github/CODEOWNERS)).

## Checking locally

```bash
python -m unittest discover -s tests
python scripts/check_index.py --offline   # structure only
python scripts/check_index.py             # also downloads every release
```

Licensed under the BSD 3-Clause licence ([LICENSE](LICENSE)).
