# homeapps-hub

A self-hosted family start page, intended for a **public GitHub repository**. It serves three pages from one Docker image:

- **Parents hub**: tiles and bars linking to the family's self-hosted apps (typically behind a Cloudflare tunnel).
- **Kids hub**: a bigger, simpler version showing only the links marked *Available for Kids*.
- **School Menus** (optional): a school's breakfast and lunch for the week, from the Nutrislice API.

Everything is set on a **configuration page served only on localhost**. No personal data is stored in the code.

## Privacy rules (public repo)

- Never commit personal data: no family names, real domains, school or district names, hostnames, or IP addresses. Examples use `example.com`, "Your School" and `yourdistrict`.
- Personal settings live only in `data/config.json` and `compose.override.yaml`, both git-ignored. Never commit them and never copy their contents into code, docs, tests or commit messages.
- Before every commit, stage the changes and run this check; it must print nothing:
  `git grep --cached -n -i -E -f .privacy-terms`
  `.privacy-terms` is git-ignored and holds the owner's personal words as one regular expression; if it's missing, ask the owner before committing.
- Never push to GitHub, change the repository's visibility or create releases without the owner's explicit OK in the conversation.

## Architecture

Two containers from one image (`homeapps-hub:local`), defined in `compose.yaml`:

| Service | Container | What it runs | Network exposure |
|---|---|---|---|
| `hub` | `homeapps-hub` | `app/hub.py`: the public pages (port 8080) | Host port `${HUB_PORT:-8080}`, or only a tunnel network via `compose.override.yaml` |
| `config` | `homeapps-hub-config` | `app/admin.py`: the configuration page (port 8095) | `127.0.0.1:${CONFIG_PORT:-8095}` only. Never route it through a tunnel. |

- The image's `APP` env var picks the module (`hub` or `admin`), `PORT` the port. gunicorn: 1 worker, 4 threads, `--no-control-socket` (the root filesystem is read-only).
- Both share `./data` (`/data` in the containers). `config` writes `data/config.json` atomically, and `hub` mounts it read-only and re-reads it when its modification time changes, so a save goes live without a restart.
- The two apps are separate on purpose: the public container contains no settings routes at all, and the config container isn't on the tunnel network.
- Config app defenses, in addition to the localhost-only port: it rejects any `Host` header that isn't localhost (DNS rebinding), and every POST must be JSON with header `X-HomeApps: 1` and a localhost `Origin` (blocks cross-site form posts).

## Layout

```
app/
  hub.py            public app: hostname/path -> page, security headers, /healthz
  admin.py          config app: settings page, save API, Nutrislice search API, /preview/<page>
  config_store.py   config defaults, validation (the single source of truth for allowed values), atomic save
  render.py         builds hub and menu pages from the config (shared by both apps)
  nutrislice.py     Nutrislice API: district school list, school menu types, weekly menus, caches
  palettes.py       the four color palettes
  templates/        _base.html, hub.html, menus.html, admin.html
  static/           admin.js, admin.css (config page only)
tests/
  test_app.py       stdlib unittest suite (validation, routing, Nutrislice, admin defenses)
data/               config.json lives here (git-ignored)
compose.yaml, compose.override.example.yaml, .env.example, Dockerfile, requirements.txt
```

## Pages and routing

- `/parents`, `/kids`, `/menus` always work on any hostname.
- `/`: if the request's hostname matches one assigned on the config page (`hostnames.parents|kids|menus`), that page; otherwise the Parents hub.
- Cross-links use the page's hostname (`https://<host>/`) when one is set, else its path (and stay on `/preview/<page>` while previewing). Implemented in `render.page_url`.
- `/kids` returns 404 when the Kids hub is turned off; `/menus` returns 404 until School Menus is on and a school and at least one meal are chosen.
- Cloudflare routes must not set `httpHostHeader`; the hub relies on the visitor's original Host header.

## Configuration model (`data/config.json`)

Validated by `config_store.validate`. Keep the config page, the validator and this section in sync.

- `version`: schema version (`1`).
- `palette`: one of `midnight`, `sunrise`, `forest`, `berry` (see `palettes.py`).
- `parents_title` (default "Parents Hub"), `kids_title` (default "Kids Hub"), `kids_enabled`.
- `hostnames`: optional per-page hostnames; must be different from each other.
- `links`: up to 10 rows. Config page columns, in this order: **Active, Icon, Title, Subtitle, External link** (pre-filled `https://`), **Placement** (Grid / Above Grid / Below Grid), **Available for Kids**. Active links show on the Parents hub; `kids: true` also shows them on the Kids hub. Icons come from the fixed `ICONS` list.
  - **The owner approves any new column.** Ask before adding fields to links.
- `menus`: `enabled`, `title`, `subtitle` (hub link; defaults to the school name), `icon`, `placement`, `kids`, plus the Nutrislice selection: `district`, `school_slug`, `school_name`, `breakfast_slug/_name`, `lunch_slug/_name`.
- Hub item order: School Menus first, then links in table order. Within each placement: Above Grid bars, Grid tiles, Below Grid bars. Tile colors follow the palette's `tiles` list in item order. An odd last grid tile spans the full row.

## Nutrislice

There is no nationwide school search, so the config page works per district:

1. The user enters a district code, or pastes any Nutrislice link (`https://<district>.nutrislice.com/menu/<school>`; `nutrislice.parse_district_input` extracts the district and a school hint).
2. `GET https://<district>.api.nutrislice.com/menu/api/schools/` lists the district's schools (cached 1 hour). The page filters them as the user types.
3. After the user picks a school, the second query returns its active menu types from the district list (cached 1 hour), and the page pre-selects the ones named Breakfast and Lunch.
4. Weekly menus: `.../menu/api/weeks/school/<school>/menu-type/<menu>/<yyyy>/<mm>/<dd>/`, cached 30 minutes; empty or failed weeks aren't cached. `?week=N` is limited to -26..26, and weekends show the next week.

District and slugs are validated against strict patterns before any request (no arbitrary URLs are fetched).

## Build, test and deploy

Work on a branch; ask the owner before merging or pushing to `main`. Deploy only from `C:\Projects\homeapps-hub`, never from a worktree. Only touch the `homeapps-hub` and `homeapps-hub-config` containers. Never run `docker compose down -v` or any prune command.

- **Local override**: this machine has a git-ignored `compose.override.yaml` that changes the hub's host port and network. Compose loads it automatically; don't copy its values into committed files. Optional variables (`TZ`, `HUB_PORT`, `CONFIG_PORT`) are documented in `.env.example`.
- **Data**: all settings are `data/config.json` on a bind mount (no Docker volumes). Back it up before deploying:
  ```powershell
  Copy-Item data\config.json "$env:USERPROFILE\homeapps-hub-config-$(Get-Date -Format yyyyMMdd-HHmm).json"
  ```
- **Validate** the compose files: `docker compose config --quiet`
- **Drift check** (does compose still match what's running?): compare
  `docker compose config --hash '*'` with
  `docker inspect homeapps-hub homeapps-hub-config --format '{{.Name}} {{index .Config.Labels "com.docker.compose.config-hash"}}'`
  (in PowerShell or Git Bash; equal hashes mean `up -d` won't recreate the containers).
- **Build**: `docker compose build`
- **Deploy**: `docker compose up -d --build`, then `docker compose ps` (both `healthy`) and `docker compose logs --tail 50 hub config`.
- **Health**: `/healthz` on both apps (the Dockerfile healthcheck uses `$PORT`):
  `docker exec homeapps-hub python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8080/healthz').status)"`
  `docker exec homeapps-hub-config python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8095/healthz').status)"`
- **Test**: run the stdlib `unittest` suite (locally if Flask is installed, or in the image):
  `docker run --rm -v "${PWD}/tests:/srv/tests:ro" homeapps-hub:local python -m unittest discover -s /srv/tests -v`
  Then complete the live/visual checks in the testing checklist below.
- Config page: http://localhost:8095. Public pages: http://localhost:${HUB_PORT:-8080} unless an override changes or removes the host port.
- After editing Python, templates or static files, rebuild and redeploy with `docker compose up -d --build`.

## Testing checklist

Before committing a change, check:

- Each page by path and by assigned hostname, e.g. `docker exec homeapps-hub python -c "import urllib.request as u; print(u.urlopen(u.Request('http://127.0.0.1:8080/', headers={'Host': 'kids.example.com'})).status)"`.
- Saving from the config page and seeing the change on the hub without a restart.
- The config API rejects a foreign `Host`, a POST without `X-HomeApps`, and a foreign `Origin` (all 403).
- The pages in a dark and a light palette at phone width (375px), with no horizontal overflow.
- The privacy grep above prints nothing.

## Conventions

- Plain HTML, CSS and vanilla JS; no front-end build step or frameworks.
- All page text is rendered through Jinja autoescaping. Never mark user-provided config values `|safe`.
- In templates, don't name dict keys after dict methods (`items`, `keys`, `values`): Jinja resolves `x.items` to the method.
- Pin Python dependencies in `requirements.txt`.
- Keep `README.md` current for people installing the project: when a change affects setup, the config page or features, update the README in the same commit. Suggest updating the GitHub repository's About description and topics (`gh repo edit`) when the project's purpose or features change.
