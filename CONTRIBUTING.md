# Branching convention

One branch per GitHub issue, merged into `main` via PR. This keeps the commit
history readable and lets each PR map cleanly back to a phase/step in the
build plan and its issue.

**Branch name format:** `feature/<phase-number>-<short-desc>`

Examples:
- `feature/1-flag-schema`
- `feature/2-llm-as-judge`
- `feature/3-canary-analysis`
- `feature/6-demo-recording`

## Workflow

```bash
# Start work on an issue (e.g. issue #3, "Implement targeting rules")
git checkout main
git pull
git checkout -b feature/1-targeting-rules

# ... make changes, commit ...
git add .
git commit -m "Implement segment/geo/metadata targeting rules"
git push -u origin feature/1-targeting-rules

# Open a PR, linking it to the issue so it auto-closes on merge
gh pr create --fill --base main --body "Closes #3"

# After review/CI passes, merge (squash keeps main's history one-commit-per-step)
gh pr merge --squash --delete-branch
```

## Tagging phase completion

After merging all PRs for a phase, tag the release so your repo history
documents progress phase-by-phase (useful to walk through in interviews):

```bash
git checkout main && git pull
git tag -a v0.1-phase1 -m "Phase 1 complete: flag evaluation engine"
git push origin v0.1-phase1
```
