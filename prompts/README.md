# Prompt fixtures

## `prompt.txt`

Blocks of text separated by lines that contain **only** ASCII hyphens (`-`, three or more) are distinct prompts.

## `prompts.json`

Each prompt has:

- **`id`** — 1-based order in `prompt.txt`
- **`text`** — full prompt body (unchanged)
- **`properties`** — optional object; each subsection is present only if that block appears in the prompt:

  - **`properties.configuration`** — after **`Configuration:`**, bullets **`Label: Value`** become:

```json
{ "label": "Domain name", "value": "Bow_River", "key": "domain_name" }
```

(`key` is a snake_case hint from `label`.)

  - **`properties.use`** — array of `{ "key", "value" }` from **`Use <key> <value>`** lines (trailing stylistic `.` trimmed from values).
  - **`properties.only_perform_steps`** — string array from **`- workflow_step`** lines immediately following **`Only perform these steps:`**.

Anything else (**`Set …`**, prose constraints, commas in **Run validate_config, …**) stays under **`text`** unless you extend the converter.

Regenerate after editing `prompt.txt`:

```bash
python3 convert_prompt_txt_to_json.py prompt.txt -o prompts.json
```
