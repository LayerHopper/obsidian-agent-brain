---
name: obsidian-writing
description: Create or change Obsidian notes, properties, embeds and Bases views (.base) in this vault correctly. Load for any substantial .md or .base work.
---

# Writing for Obsidian

The rules in `AGENTS.md` and `System/Note rules.md` take precedence. This skill only provides the syntax.

## Markdown

- Internal links: `[[Note]]`, `[[Folder/Note]]`, `[[Note#Heading]]`, `[[Note|Display text]]`. In tables, escape the vertical bar: `[[Note\|Text]]`.
- Embeds: `![[Note]]`, `![[Image.png|400]]`, a Bases view with `![[Views/Projects.base#Active]]`.
- External links: `[Text](https://…)`.
- Use callouts sparingly: `> [!note] Title` and below it `> Text`. Other kinds are `tip`, `warning`, `question`.
- Tasks: `- [ ] open`, `- [x] done`.

## Properties (frontmatter)

Between two `---` lines at the very top, YAML:

```yaml
---
up: "[[Areas/Work]]"
status: active
as_of: 2026-10-01
aliases: [Relaunch, New website]
---
```

- Always put wikilinks in properties in quotes.
- Dates as `YYYY-MM-DD`.
- Lists either as `[a, b]` or one line per entry with `  - a`.
- Do not invent properties that no view and no rule uses.

## Bases (`.base` files)

YAML in this order: `filters` (which notes), optionally `formulas`, `properties` (display names), `views` (one or more views).

```yaml
filters:
  and:
    - file.ext == "md"
    - file.inFolder("Projects")
    - status
properties:
  note.status:
    displayName: Status
views:
  - type: table
    name: Active
    filters:
      and:
        - status == "active"
    order:
      - file.name
      - status
      - file.mtime
    sort:
      - property: file.mtime
        direction: DESC
    limit: 10
```

- File properties: `file.name`, `file.path`, `file.folder`, `file.ext`, `file.ctime`, `file.mtime`, `file.size`, `file.links`, `file.backlinks`.
- Note properties directly by name (`status`), in `properties` as `note.status`.
- Check for a missing property: `status == null`. Present: just `status` as a filter line.
- Subtracting dates gives a duration: `(today() - date(as_of)).days`.
- After changing: check the YAML indentation; every `formula.x` used in `order` must be listed under `formulas`. Then open the view in Obsidian and check that it shows rows.

## Canvas (`.canvas`)

JSON with `nodes` and `edges`. Every node needs a unique `id`, `type` (`text`, `file`, `link`, `group`), `x`, `y`, `width`, `height`. Edges refer to existing IDs with `fromNode` and `toNode`. After writing, parse the JSON.
