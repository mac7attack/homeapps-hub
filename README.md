# homeapps-hub

A simple, good-looking start page for your family's self-hosted apps, with a separate **Kids hub** and an optional **School Menus** page showing your school's breakfast and lunch from Nutrislice.

Everything is configured on a settings page that only opens on the computer running it. No code editing is needed.

- **Parents hub**: big tappable tiles and bars linking to your apps (Jellyfin, Audiobookshelf, a wiki, anything with a URL).
- **Kids hub**: larger and simpler, showing only the links you mark *Available for Kids*.
- **School Menus**: this week's breakfast and lunch, with next and previous week buttons. Find your school with the built-in Nutrislice search.
- **Four color palettes**: Midnight, Sunrise (light), Forest and Berry.
- Works great behind a **Cloudflare tunnel**: one route is enough, or give each page its own hostname.
- Small and locked down: Python + Flask + gunicorn, non-root, read-only containers.

## Quick start

Requirements: Docker with Docker Compose.

```bash
git clone https://github.com/<you>/homeapps-hub.git
cd homeapps-hub
docker compose up -d --build
```

1. Open the configuration page at **http://localhost:8095** (on the same computer).
2. Set the hub titles, pick a palette, add your links, and press **Save changes**.
3. Open the hub at **http://localhost:8080**. The Kids hub is at `/kids` and School Menus at `/menus`.

On Linux, if saving fails with a permissions error, make the data folder writable by the container's user (UID 1000):

```bash
sudo chown 1000:1000 data
```

## The configuration page

| Section | What it does |
|---|---|
| **Pages** | Parents Hub Title, Kids Hub Title, and a switch to turn the Kids hub on or off. |
| **Color palette** | Choose one of four palettes. |
| **Links** | Up to 10 links: Active, Icon, Title, Subtitle, External link, Placement (*Grid* tile, or a full-width bar *Above Grid* / *Below Grid*), and Available for Kids. Every active link shows on the Parents hub. |
| **School menus** | Turn on the menu page, set its title, icon and placement, and find your school (see below). |
| **Addresses** (optional) | Give each page its own hostname, such as `kids.example.com`. |

Use the **Preview** links at the top to see the saved pages. Changes are live as soon as you save; no restart needed.

### Finding your school on Nutrislice

Nutrislice organizes menus by school district, so the search starts there:

1. Open your school's menu on nutrislice.com and copy the address, for example `https://yourdistrict.nutrislice.com/menu/your-school`. Paste it into **Find your school** (or type just the district code, `yourdistrict`) and press **Find schools**.
2. Type part of your school's name and click it in the list.
3. Check the **Breakfast menu** and **Lunch menu** choices (they're pre-selected when the names match), then save.

## Publishing with a Cloudflare tunnel

If cloudflared runs in Docker on the same machine, you don't need a host port at all:

1. Copy `compose.override.example.yaml` to `compose.override.yaml` and put your cloudflared container's Docker network name in it.
2. Run `docker compose up -d --build`.
3. In Cloudflare Zero Trust → your tunnel → **Public hostnames**, add a hostname with service **HTTP → `homeapps-hub:8080`**.

Every page works on that one hostname (`/`, `/kids`, `/menus`). To give pages their own hostnames instead, point each hostname at `homeapps-hub:8080` and enter them under **Addresses** on the configuration page. Leave the route's *HTTP Host Header* setting empty; homeapps-hub uses the visitor's hostname to choose the page.

**Never publish the configuration page through a tunnel or on your network.** It has no password because it only listens on `127.0.0.1`.

## Settings and backups

All settings are in `data/config.json`. Back up that file to keep your setup. It's excluded from Git, so your links and school never end up in a repository.

| Variable | Default | Purpose |
|---|---|---|
| `HUB_PORT` | `8080` | Host port for the public pages |
| `CONFIG_PORT` | `8095` | Localhost port for the configuration page |
| `TZ` | `America/New_York` | Time zone used to work out "today" on the menu page |

Set them in a `.env` file next to `compose.yaml`; copy `.env.example` to start.

## Updating

```bash
git pull
docker compose up -d --build
```

## Changelog

### 2026-12-07

- **Preview navigation**: Cross-links now stay on `/preview/<page>` while previewing from the configuration page, even when custom hostnames are configured.
- **School Menus**: The menu page now uses your configured icon (header and favicon), fetches Breakfast and Lunch in parallel for faster week loads, and reuses the cached district school list when picking a school.
- **Configuration page UX**: Pressing Enter now submits and saves the form, the first-run notice dismisses after saving, and filtering schools always uses the district from the active search results.
- **Hardening & cleanup**: Tightened localhost `Host`/`Origin` checks with standard URL parsing, enforced Nutrislice slug validation before menu requests, deduplicated templates and `compose.yaml`, and added a stdlib unit test suite (`tests/test_app.py`).

## License

MIT. See [LICENSE](LICENSE).
