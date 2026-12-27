# Transfer skills

What a person or an AI agent needs to rebuild, change or extend the Business Profiler without having been there when it was made.

| Read | For |
|---|---|
| [KNOWLEDGE.md](KNOWLEDGE.md) | What was asked for, what was decided and why, the exact rules of the engine, the sample deal, and the mistakes worth not repeating |
| [ARCHITECTURE.md](ARCHITECTURE.md) | The C4 model in Mermaid, runtime views, storage and technology |
| [skills/](skills) | Step-by-step instructions an agent can load |

## The skills

| Skill | Use it to |
|---|---|
| [rebuild-business-profiler](skills/rebuild-business-profiler/SKILL.md) | Build the whole application again, in order, with a check after each step |
| [export-to-kirograph](skills/export-to-kirograph/SKILL.md) | Store any non-code graph in KiroGraph so its tools work on it |
| [teach-the-profiler](skills/teach-the-profiler/SKILL.md) | Add a sector, concept, process, clause, statement or finding |
| [build-profiler-ui](skills/build-profiler-ui/SKILL.md) | Change the pages, the graph or the process maps |
| [verify-business-profiler](skills/verify-business-profiler/SKILL.md) | Test it, check the running app, and retake the README screenshots |

They use the `SKILL.md` format that Claude Code and Cursor both read. To switch them on for this repository, copy them to where your tool looks:

```sh
mkdir -p .claude/skills && cp -R transfer-skills/skills/. .claude/skills/    # Claude Code
mkdir -p .cursor/skills && cp -R transfer-skills/skills/. .cursor/skills/    # Cursor
```

## To rebuild

Give an agent this repository, or only this folder, and say:

> Read `transfer-skills/README.md`, then use the rebuild-business-profiler skill to build the application.

The source code in the repository is the final authority. If it disagrees with this folder, trust the code and correct the folder.

## What is not here

- **The tools' own built-in skills.** They come with Claude Code and Cursor.
- **Chat transcripts.** Their useful content is in `KNOWLEDGE.md`.
- **Proof of a rebuild from this folder alone.** The facts were checked against the code and the running app, but nobody has yet rebuilt the application using only these files.
