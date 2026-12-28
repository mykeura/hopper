# Hopper

**Hopper by @mykeura adds and manages custom OpenRouter models in Hermes without modifying the built-in catalog.**

![Hopper for Hermes](images/hopper.jpg)

Hopper gives you a small, personal OpenRouter catalog that you can edit from the command line. It can contain free models while they are temporarily available, as well as paid models available through OpenRouter. Model availability and pricing are controlled by OpenRouter and may change.

## Add your first model

**New installations start with an empty catalog.** Upgrading keeps your existing
list. Hopper never adds a model automatically.

1. Install Hopper using the [installation instructions](#install-or-upgrade)
   and configure your OpenRouter API key in Hermes.
2. Copy an ID from [OpenRouter Models](https://openrouter.ai/models). Check its
   price and availability before using it. The commands below use
   `openai/gpt-4o-mini` as an example. Replace it with your chosen ID.
3. Run the commands for your platform. The first adds the model and the
   second prints your catalog.

**Linux / macOS**

```bash
python3 ~/.hermes/plugins/hopper/manage.py add "openai/gpt-4o-mini"
python3 ~/.hermes/plugins/hopper/manage.py list
```

**Windows PowerShell**

```powershell
py "$env:LOCALAPPDATA\hermes\plugins\hopper\manage.py" add "openai/gpt-4o-mini"
py "$env:LOCALAPPDATA\hermes\plugins\hopper\manage.py" list
```

On a fresh installation, `list` should now print just `openai/gpt-4o-mini`.
Open the Hermes model picker and choose **Hopper**. If the list is stale,
press **Refresh models**.

To add several models at once, pass each ID as a separate argument, for
example `add "openai/gpt-4o-mini" "anthropic/claude-sonnet-4"`. Hopper
checks the ID format locally. It does not check availability or pricing.

## Manage models

Hopper works with **OpenRouter**. Copy model IDs from
[openrouter.ai/models](https://openrouter.ai/models), in the form
`provider/model-name` including any `:free` suffix. Traffic and billing go
through your normal `OPENROUTER_API_KEY`. If you point OpenRouter at a
proxy or regional endpoint with `OPENROUTER_BASE_URL`, Hopper follows the
same override.

Hopper stores its catalog in a single text file under your Hermes home
directory:

| OS | Hermes home | Models file |
|----|-------------|-------------|
| Linux / macOS | `~/.hermes` | `~/.hermes/plugin-data/hopper/models.txt` |
| Windows | `%LOCALAPPDATA%\hermes` | `%LOCALAPPDATA%\hermes\plugin-data\hopper\models.txt` |

If you set the `HERMES_HOME` environment variable, that path is used instead
of the defaults above. You can also point Hopper at a specific catalog with
`HOPPER_MODELS_FILE`.

### With the CLI (recommended)

The bundled helper lives at `<hermes home>/plugins/hopper/manage.py`.
Replace `provider/model-id` with an ID copied from
[openrouter.ai/models](https://openrouter.ai/models), such as
`openai/gpt-4o-mini`.

**Linux / macOS:**

```bash
python3 ~/.hermes/plugins/hopper/manage.py list
python3 ~/.hermes/plugins/hopper/manage.py add "provider/model-id"
python3 ~/.hermes/plugins/hopper/manage.py remove "provider/model-id"
python3 ~/.hermes/plugins/hopper/manage.py file
```

**Windows (PowerShell):**

```powershell
py "$env:LOCALAPPDATA\hermes\plugins\hopper\manage.py" list
py "$env:LOCALAPPDATA\hermes\plugins\hopper\manage.py" add "provider/model-id"
py "$env:LOCALAPPDATA\hermes\plugins\hopper\manage.py" remove "provider/model-id"
py "$env:LOCALAPPDATA\hermes\plugins\hopper\manage.py" file
```

**Windows (CMD):**

```bat
py "%LOCALAPPDATA%\hermes\plugins\hopper\manage.py" list
py "%LOCALAPPDATA%\hermes\plugins\hopper\manage.py" add "provider/model-id"
py "%LOCALAPPDATA%\hermes\plugins\hopper\manage.py" remove "provider/model-id"
py "%LOCALAPPDATA%\hermes\plugins\hopper\manage.py" file
```

Commands:

| Command | What it does |
|---------|----------------|
| `list` | Print the configured model IDs |
| `add "provider/model-id" …` | Add one or more OpenRouter model IDs |
| `remove "provider/model-id" …` | Remove one or more OpenRouter model IDs |
| `reset` | **Clear all models** and leave an empty catalog |
| `file` | Print the full path to `models.txt` |

On Windows, use `python` instead of `py` if the Python launcher is not
installed.

### Editing the file directly

Open the models file from the table above (or run the `file` command to print
its exact location) in any text editor and save it as UTF-8.

- One **OpenRouter** model ID per line, copied from
  [openrouter.ai/models](https://openrouter.ai/models):
  - `provider/model-name` — e.g. `z-ai/glm-5.3-flash` or `moonshotai/kimi-k3.1-pro`
  - `provider/model-name:free` — free variants
- Blank lines are ignored.
- Lines starting with `#` are comments (note: the `add`/`remove`/`reset`
  commands rewrite the file, so only the built-in header comments are kept).
- Duplicate IDs are saved once.
- An empty catalog is valid: it hides every Hopper model.

Save the file, then open the model picker or press **Refresh models** in
the selector so the updated catalog appears.

After saving changes, the CLI tries to clear Hopper's entry in the Hermes
model cache. If another process holds the cache lock for too long, the CLI
leaves the cache untouched. Use **Refresh models** to reload the saved list.
The `list` and `file` commands are read-only.

## Install or upgrade

Copy this directory to `~/.hermes/plugins/hopper` (or install it with
`hermes plugins install mykeura/hopper`), then:

1. Restart Hermes (or its gateway).
2. Open **Capabilities → Plugins** and click **Rescan**.
3. Confirm Hopper is listed as a model provider.
4. [Add your first model](#add-your-first-model) and select it in Hermes.

Copy the entire plugin directory, including `hopper_catalog.py`.
Your existing model list (`~/.hermes/plugin-data/hopper/models.txt`) is kept
on upgrade. If your catalog still contains a formerly bundled model, use
`remove` with its ID to remove just that entry. **`reset` clears the entire list.**

To unload Hopper, run `hermes plugins remove hopper`. Note that
`hermes plugins disable` does not currently unload model providers — the
provider keeps registering until the plugin directory is removed (an
upstream Hermes limitation, not something Hopper can opt out of).

## A little help for the project

If you are considering the Nous Portal **Plus** plan, you can use [my Nous Portal referral link](https://portal.nousresearch.com/r/mykeura). Your first month costs **$5 instead of $20**, and I receive a $10 referral credit that helps cover the API usage behind my ongoing work on Hopper and related Hermes plugins. It is entirely optional, but it is a simple way for both of us to benefit.

The offer is for new customers starting a new Plus subscription. It applies to the first invoice, and each payment card can be used for only one referral. If the card has already backed another referral, the discount is reversed and no referral reward is paid.

## License

This project is licensed under the [MIT License](LICENSE): you may use, copy, modify and redistribute it freely, with attribution. Hermes Agent and OpenRouter are separate projects/services — Hopper is an independent plugin, not affiliated with or endorsed by the Hermes authors, Nous Research or OpenRouter.
