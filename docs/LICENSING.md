# Licensing – what it does and doesn't protect

> **This is not legal advice.** It explains the setup in plain words. For commercial plans or a
> dispute, ask a lawyer who handles software licensing in your country.

## The app's own license

[LICENSE](../LICENSE) is an "all rights reserved" end-user license:

- ✅ Anyone may download and **use** the unmodified app, at home or at work, for free.
- ❌ Nobody may **change** it, **reverse-engineer** it, **copy/share/redistribute** it, or **sell** it.
- The source code is public **for transparency only**; seeing it gives no right to reuse it.

## What a public GitHub repository means

GitHub's Terms of Service say that when you make a repository public, other GitHub users may
**view it and fork it on GitHub** (make their own copy of the repository there). Your license
doesn't override that. What your license *does* forbid is using, changing or distributing that code
or the app outside those GitHub permissions. In practice: people can see and fork the code, but
they may not legally ship or sell a modified version.

If that isn't enough protection for you, the alternative is below. **You decide; nothing has been
changed.**

## Option: private source code, public downloads

- Make this repository **private** (Settings → General → Danger Zone → Change visibility).
  Note: releases of a private repository are private too, and branch protection on a private
  repository needs a paid GitHub plan.
- Create a second, **public** repository just for downloads (for example `Frmt_Cnvrtr-releases`)
  containing only a README and the license.
- Change the release workflow to publish the installer to that public repository (it needs a
  personal access token stored as a repository secret), and change `REPO_NAME` in
  `src/frmt_cnvrtr/__init__.py` so the app's update check looks there.

This is about an hour's work; ask and it can be set up.

## Third-party components

The app includes open-source libraries, each under its own license (MIT, BSD, Apache, PSF, LGPL).
They are listed in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md), and their full license texts
ship with the app in the `licenses` folder and are reachable from **Help → About**.

The one "copyleft" component is **Qt** (the window toolkit), used under the **LGPL-3.0**. The LGPL
allows use in closed-source apps as long as Qt stays a separate, replaceable library and its
license and source location are provided. The app is packaged so that Qt's files sit as separate
DLLs in the install folder, and the notices say where Qt's source is available. Your own
license's "no modification" rule explicitly does not stop anyone from replacing those Qt files,
as the LGPL requires.

Components with licenses that would force the app to become open source (for example Pandoc,
GPL; PyMuPDF, AGPL) were deliberately **not** used. Keep it that way: before adding any new
library, check its license (MIT, BSD, Apache, PSF, MPL are fine; GPL/AGPL are not; LGPL only
as a separate replaceable file).
