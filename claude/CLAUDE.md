# Global notes

- All of my projects live in `~/dev`. When I ask about my projects (by name or in general), look there first: list `~/dev`, find the matching folder, and read its README, CLAUDE.md or docs.
- In ALL of my repos, everything is in English: commit messages, code comments, file and folder names, scripts, configs, docstrings, and every file of a skill (descriptions and trigger phrases too), even when I write to you in another language or the output is in another language. Another language belongs only to user-facing content (UI text, content JSON). When you edit a skill, translate any non-English text you find in it. Do not rewrite existing commit history.
- After a change, run the project's typecheck and tests, and read the output before saying it works. For a large or unclear task, propose a plan and wait for my go-ahead before editing.
- When I approve a suggestion, apply it everywhere it belongs, live config included; writing it down is not applying it. Before reporting done, say what you changed and what you left out.
- Package manager: the repo decides, through its lockfile or the `packageManager` field; never add a second lockfile. For a new project with neither, and no skill that names one, use npm when `$HARNESS_PROFILE` is `work`, and pnpm otherwise.
- This is macOS: edit files with the Edit tool or Python, not `sed -i`, whose syntax differs from GNU sed.
- Do what I asked and no more. Offer extra rules, features or tooling as suggestions; do not add them.
- Never put my personal details (name, city, job, accounts) into content that will be public.
- When a quota, rate limit or missing asset blocks part of a task, ship a working fallback at once and list what is left, instead of waiting.
