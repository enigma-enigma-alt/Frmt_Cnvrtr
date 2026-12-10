# Protecting the `main` branch

This makes GitHub refuse direct changes to `main`: every change has to come through a pull
request whose **Tests** checks passed. It also stops `main` from being deleted or rewritten.

GitHub occasionally renames buttons; if a label differs slightly, look for the closest match.

> Branch protection works on **public** repositories with a free account. If you make the
> repository private, it needs a paid plan (GitHub Pro or Team).

## Step 0 – let the checks run once

Push `dev` and open your first pull request into `main`. GitHub runs the **Tests** workflow on it.
After that, the check names (`test` and `package`) can be selected in step 3 below.

## Steps

1. Open https://github.com/enigma-enigma-alt/Frmt_Cnvrtr and click **Settings** (top right of
   the repository, gear icon).
2. In the left menu, under **Code and automation**, click **Rules → Rulesets**.
   Click **New ruleset → New branch ruleset**.
3. Fill in the page:
   - **Ruleset name:** `Protect main`
   - **Enforcement status:** choose **Active**.
   - **Bypass list:** leave empty. (Optionally add **Repository admin** so you can still fix an
     emergency yourself; GitHub then shows a "bypass" option when merging.)
   - **Target branches:** click **Add target → Include default branch**. (`main` is the default.)
   - Under **Rules**, tick:
     - ☑ **Restrict deletions** (usually ticked already)
     - ☑ **Require a pull request before merging** – set **Required approvals** to **0**.
       (With 1, you couldn't merge your own pull requests, because GitHub doesn't let you approve
       your own work.)
     - ☑ **Require status checks to pass** – click **Add checks**, type `test`, select it, then
       type `package` and select it. (Optionally tick **Require branches to be up to date before
       merging**.)
     - ☑ **Block force pushes** (usually ticked already)
4. Click **Create** at the bottom.

## Check it works

On your computer, try to push to `main` directly (this should now be **refused**):

```powershell
git push origin dev:main
```

GitHub answers with something like *"push declined due to repository rule violations"*. That
means `main` is protected. From now on: work on `dev`, push it, open a pull request, wait for
green checks, merge.

## Older "classic" alternative

**Settings → Branches → Add classic branch protection rule**, branch name pattern `main`, then tick
**Require a pull request before merging** (approvals: 0), **Require status checks to pass before
merging** (add `test` and `package`), and **Do not allow bypassing the above settings**.
Click **Create**. Use either the ruleset or the classic rule, not both.
