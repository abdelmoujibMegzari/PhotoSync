Follow these steps exactly to commit the current changes.

## 1. Understand the changes

Run these in parallel:
- `git diff` — unstaged changes
- `git diff --cached` — staged changes
- `git status` — overall state

## 2. Stage files

Stage all relevant modified files. Never stage `.env`, secrets, or large binaries.

## 3. Write the commit message

Follow Conventional Commits format:
```
type(optional-scope): short description

Longer explanation if needed. Focus on the WHY, not the what.
The diff already shows what changed.
```

Allowed types: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `ci`, `build`, `perf`

The subject line must be under 72 characters.

## 4. Update project state

Read `docs/project-state.md` and update it if the changes affect any of the following:
- **What is built** — a new feature is complete or an existing one was meaningfully changed
- **Known limitations / hardcoded** — a limitation was resolved or a new one introduced
- **Planned features** — something moved from planned to built, or a new item should be added

If nothing in the diff touches these areas (e.g. a pure `fix` or `chore`), leave the file unchanged.
Stage the file if it was modified.

## 5. Create a changelog entry

Before committing, create a file at:
```
docs/changelog/YYYY-MM-DD-<short-slug-matching-commit>.md
```

Use today's date. The slug should match the commit subject (kebab-case, no special chars).

This file is **read by Claude in future sessions** to quickly reconstruct project context.
Write it so that Claude can understand what changed, why, and how — without reading the full diff.

File format:
```markdown
# YYYY-MM-DD — <commit subject>

## What changed
One or two sentences. Focus on the feature or fix, not the mechanics.

## Why
One sentence on the motivation (bug, design decision, user feedback, etc.).
Omit if obvious from "what changed".

## Key details
- Which files/modules are involved and what they do
- Any non-obvious patterns, constraints, or trade-offs introduced
- Anything a future developer (or Claude) would need to know to work safely in this area

## Status
`complete` | `partial` — and one line on what remains if partial.
```

Rules:
- Keep the whole entry under 20 lines.
- Skip sections that have nothing meaningful to say (e.g. no "Why" if it is self-evident).
- Never copy-paste code blocks — describe the pattern in plain English instead.
- Do not list every file changed — only the ones that carry meaningful context.

Stage the changelog file.

## 6. Commit

```bash
git commit -m "$(cat <<'EOF'
<full commit message here>

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```

If the pre-commit hook fails, fix the issues, re-stage, and create a **new** commit — never amend.
