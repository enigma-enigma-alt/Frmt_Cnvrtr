# Publishing a new version

Publishing is automatic: you push a **version tag** and GitHub builds, tests and publishes the
release (installer, portable zip and checksums) on its own computers. You never upload files by
hand.

## Before you start

- All the work you want to release is merged into `main` through a pull request.
- The **Tests** checks on that pull request were green.
- You ran through [MANUAL_TEST_CHECKLIST.md](MANUAL_TEST_CHECKLIST.md) on a clean PC with an
  installer built from that code (`build.ps1`, or the "Artifacts" download on the pull request).

## Steps

Versions look like `1.0.0`. Raise the last number for fixes (`1.0.1`), the middle one for new
features (`1.1.0`), the first for big changes (`2.0.0`).

1. On the `dev` branch, change the version in `src/frmt_cnvrtr/__init__.py`:
   ```python
   __version__ = "1.0.0"
   ```
2. In `CHANGELOG.md`, rename `## [Unreleased]` to the version and date, e.g.
   `## [1.0.0] - 2027-01-15`, and add a new empty `## [Unreleased]` above it.
   That section becomes the text of the GitHub release.
3. Commit, push and merge into `main` with a pull request as usual:
   ```powershell
   git add src/frmt_cnvrtr/__init__.py CHANGELOG.md
   ```
   ```powershell
   git commit -m "Release 1.0.0"
   ```
   ```powershell
   git push origin dev
   ```
   Then open the pull request on GitHub, wait for green checks, and merge it.
4. Tag the merged `main` and push the tag (this starts the release):
   ```powershell
   git fetch origin
   ```
   ```powershell
   git tag v1.0.0 origin/main
   ```
   ```powershell
   git push origin v1.0.0
   ```
5. Watch it on GitHub → **Actions** → **Release** (about 10–15 minutes). When it's green, the new
   version is on the **Releases** page. Everyone running an older version sees the
   "new version available" notice the next time they start the app.

## If something goes wrong

- **"The tag says version X, but the app says Y"** – the tag and the number in
  `__init__.py` differ. Delete the tag, fix the number, merge, and tag again:
  ```powershell
  git push origin --delete v1.0.0
  ```
  ```powershell
  git tag -d v1.0.0
  ```
- **A test or the build failed** – open the failed step in Actions to read why. Fix it through a
  normal pull request, then delete and re-create the tag as above.
- **Trying a release first** – tag a test version like `v1.1.0rc1` (with that version in
  `__init__.py`). It is published as a **pre-release**, which the app's update check ignores.
