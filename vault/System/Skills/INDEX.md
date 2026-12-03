# Skills

Skills are executable instructions for recurring tasks. They are kept here independent of any tool, so that every agent finds them. Knowledge belongs in `Notes/`; skills describe a procedure.

## Loading rule

Before a matching task, read this index and then load **only the one matching `SKILL.md`**. Never pull the whole library into the context.

Order of precedence when they contradict: task from {{OWNER}} → project rules → `AGENTS.md` → skill → examples in the skill.

## Available skills

| Skill | Load when | Origin |
|---|---|---|
| `System/Skills/obsidian-writing/SKILL.md` | creating or changing notes, properties, embeds or Bases views (`.base`) | own version of this template |

## Adding new skills

1. A skill solves exactly one task that no existing skill covers.
2. Folder `System/Skills/<name>/` with a `SKILL.md`: header lines `name` and `description` (when to load it), then the procedure. Keep it short; long references go in `references/`.
3. Take over skills from others only with a permissive license. Write the origin (repo, commit) and the license into the table. No automatic updates from the internet.
4. One row in this table.

Good sources to learn from: `kepano/obsidian-skills` (Obsidian syntax, Bases, Canvas) and `anthropics/skills`. Take over only selected individual skills, never whole collections.
