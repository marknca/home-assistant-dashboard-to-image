# Dashboard PNG

Render trusted HTML pages or authenticated Home Assistant dashboards with Chromium and publish PNG, 1-bit BMP, or packed binary images at stable
URLs. Each dashboard has its own source, dimensions, readiness, and refresh interval.
Shared outputs can rotate between dashboards or switch at specified local times.
Defaults for the first dashboard: **1600 × 1200**, **every 300 seconds**, **dashboard.png**.

The app queues enabled outputs on startup, reloads the source for every update, and
replaces each image atomically. Failed renders leave that output's previous image
intact and retry at the next interval or dashboard switch. One render runs at a
time to bound Chromium's resource use. The viewport is captured at
one image pixel per CSS pixel; overflowing content is cropped, not scaled.

## Install on Home Assistant OS

### From a GitHub repository

1. Open **Settings → Apps → Install app** (older versions:
   **Settings → Add-ons → Add-on store**).
2. Select **⋮ → Repositories**, add the GitHub repository URL, and close the dialog.
3. Install **Dashboard PNG** from the **Dashboard PNG for Home Assistant** section.
   Home Assistant builds the image on your device; allow time for the first download.
4. Continue with **Configure the dashboard** below.

Use the repository URL, such as
`https://github.com/YOUR_USERNAME/home-assistant-dashboard-png`, rather than a
file, ZIP download, or subdirectory URL. The project must first be published with
`repository.yaml` at its root; see the project's README for publishing commands.

### From local files

1. Copy this entire `dashboard_png` folder into the local apps folder:
   `/local_apps/dashboard_png` (called `/addons/dashboard_png` on older systems).
   Use Terminal & SSH or the Samba share.
2. Open **Settings → Apps → Install app**, then **Check for updates** in the menu.
   Older versions label this **Add-ons → Add-on store**. Install **Dashboard PNG**
   from **Local apps**.
3. Continue with **Configure the dashboard** below.

### Configure the dashboard

1. Start the app and enable **Start on boot**.
2. Select **Open Web UI**, then choose a profile with **Select dashboard** or **Add dashboard**.
3. Choose **Source type**: **HTML file or web page**, or **Home Assistant dashboard**.
   For HTML, put `dashboard/dashboard.html` beside `configuration.yaml`, with any
   relative assets in that dashboard directory, and configure its path. For a native
   HA dashboard, follow [Home Assistant dashboards](#home-assistant-dashboards) below.
   Choose the image format, dimensions, filename, and refresh interval, then **Save changes**.
4. Read the app logs for `Updated dashboard.png from dashboard default (1600 × 1200)`.

If moving from a local install to a repository install, copy your options to the
new app and stop the old one before starting the new one. Home Assistant treats
them as separate installations, but both would write the same PNG by default.

The configuration directory is mounted as `/homeassistant` inside this app,
even when other Home Assistant tools call it `/config`. The output is therefore
`/homeassistant/www/dashboard.png`.

Open:

```text
http://YOUR_HOME_ASSISTANT:8123/local/dashboard.png
```

If `www` did not previously exist, restart Home Assistant Core once after the
first render so it registers the static directory.

## Upgrading from 1.0.x

Version 1.1.0 imports the existing app options into a dashboard named **Default**
on its first start. It keeps the configured source, filename, dimensions, interval,
readiness selector, and timezone. Your existing image URL continues to work.

After that import, **Open Web UI** is the place to manage all settings. The app's
old Configuration tab supplies initial values only; changing it no longer edits
the imported dashboard. Settings are stored atomically in `/data/dashboards.json`
and survive restarts, updates, and normal app backups. Do not delete the app's
data directory when updating. Invalid saved settings stop startup rather than
silently resetting your dashboards.

Upgrading from **1.1.x to 1.2.0** keeps existing profiles as **HTML file or web page**
sources. Existing PNG URLs, selectors, rotations, and time schedules are preserved.
Use the web UI to add a native Home Assistant dashboard or change a profile's type.

Upgrading to **1.3.0** keeps all existing outputs as PNG with the same filenames,
dimensions, and schedules. Monochrome output is opt-in through **Open Web UI**.

## Multiple dashboards

In **Open Web UI → Dashboards**:

1. Select **Add dashboard**, or **Duplicate** an existing dashboard.
2. Give it a name, choose its source type, and configure the source and capture settings.
3. Choose an image format and a unique matching filename, such as `office.png`, `family.bmp`, or `display.bin`.
4. Save. Enabled dashboards with **Publish its own image** checked render independently.

Use **Select dashboard** to switch between saved configurations. **Render now**
queues an immediate capture of saved settings. Previews and last-success/error
status are shown for each output. Saving applies changes without restarting the app.
An edit cancels in-progress work so an old configuration cannot publish afterward.

Turn off **Publish its own image** to use a dashboard only in shared outputs. It
must still be enabled to appear in an enabled shared output. Turn off **Enabled**
to pause a dashboard; first remove it from any enabled shared outputs. Deleting
a referenced dashboard is rejected until its schedule entries are removed.
Pausing or deleting an output retains its last image on disk.

## One URL showing different dashboards

In **Shared outputs**, select **Add shared output**, choose a name and filename,
then choose one of the following modes. You can create multiple shared outputs,
each with its own mode and schedule.

### Repeating rotation

Add dashboards in display order and set each duration in seconds. For example:

| Dashboard | Duration |
| --- | --- |
| Office | 300 seconds |
| Family | 600 seconds |

With filename `display.png`, clients always request `/local/display.png`: Office
is selected for five minutes, then Family for ten minutes, repeating continuously.
Editing the rotation starts a new cycle at the first entry. Its start time is
persisted, so restarting resumes the position appropriate to the current time;
it does not start over or replay missed slots. Editing an unrelated field keeps
the rotation position. Durations must be 10–86400 seconds.

### Time of day / week

Set the output's IANA timezone, then add switch times and weekdays. For example,
select Office at 07:00 Monday–Friday and Family at 18:00 Monday–Friday. Family
then remains selected overnight and throughout the weekend until Monday at 07:00.
Use all seven days for a daily schedule.

Entries are activation times, not start/end windows. The most recent applicable
entry stays selected until the next one, including after a restart. Two entries
cannot share a weekday and time. Daylight saving uses the first occurrence of a
repeated time; a missing spring-forward time moves forward by the clock gap
(for example, 02:30 becomes 03:30). If that coincides with another switch, the later
explicit clock time wins. The output timezone controls switching; each
dashboard's browser timezone still controls the dates/times inside its HTML.

### Refresh and publication behavior

The selected dashboard's refresh interval controls updates within its slot. A
dashboard change queues a new capture immediately, even if the normal refresh
interval has not elapsed. Actual publication follows successful rendering; allow
for capture time and any other queued outputs. Choose durations long enough for
your dashboards to render. If a different dashboard is selected when a capture
finishes, that capture is discarded. Failures keep the last successful image, so a client may
see the previous dashboard until a capture succeeds.

Each shared image inherits the selected dashboard's width and height. Configure
the same dimensions on its participating dashboards if the client needs a fixed
size. Output filenames must have one owner. To rotate into the original
`dashboard.png`, uncheck **Publish its own image** on Default, then give the shared
output that filename. Private source HTML can be reused by multiple dashboards.

At most 32 dashboard configurations and 32 shared outputs are supported, with up
to 100 entries per rotation or time schedule. One worker processes due outputs;
these limits do not guarantee the hardware can meet every configured interval.

## Output formats and 1-bit displays

Select **Image format** for each dashboard or shared output. Changing it in the web
UI updates the filename extension; save to apply. A configuration publishes one
format. To publish the same source in several formats, duplicate the dashboard or
create shared outputs referencing it. Existing files remain on disk when renamed.
Both HTML and native Home Assistant dashboard sources support all three formats.

For an **800 × 480** display, select BIN or BMP, then **Use 800 × 480** in each
participating dashboard. This sets the browser viewport; your page must fit that
layout. It does not scale a page designed for 1600 × 1200.

| Format | Filename example | Size at 800 × 480 |
| --- | --- | --- |
| PNG, full color | `dashboard.png` | Varies with image content |
| BIN, 1-bit packed buffer | `dashboard.bin` | **48,000 bytes**, no header |
| BMP, 1-bit monochrome | `dashboard.bmp` | **48,062 bytes**, including headers and palette |

A 48,000-byte pixel buffer represents 384,000 pixels when row widths are multiples
of eight. The existing 1600 × 1200 default produces a 240,000-byte BIN; choosing a
monochrome format alone does not change the dimensions.

**Monochrome conversion:** transparent pixels are composited onto white, then
converted to grayscale. Brightness below **Monochrome threshold** becomes black;
all other pixels become white. Default: 128, no dithering. Increase the threshold
to make more of the image black. The preview shows the actual monochrome output.

**BIN layout:** rows run top to bottom; pixels run left to right. The leftmost
pixel occupies the most significant bit of each byte, with **1 = white** and
**0 = black**. Each row starts at a byte boundary. If the width is not divisible
by eight, unused low bits in the final byte are white. There is no header or
palette. File size is `ceil(width / 8) × height` bytes. The client must know the
width, height, and this packing convention; use it as a byte buffer rather than
as a browser `<img>` source.

**BMP layout:** uncompressed 1-bpp Windows BMP (BI_RGB), 14-byte file header,
40-byte DIB header, and an 8-byte palette (index 0 black, index 1 white). Pixel
data starts at byte 62. Rows are stored bottom to top, with the leftmost pixel in
the most significant bit and each row padded to a multiple of four bytes. File
size is `62 + ceil(width / 32) × 4 × height`. A valid BMP is larger than the raw
pixel buffer because it carries this metadata.

Shared outputs have their own format and threshold, overriding the selected
dashboard's output encoding. Its source, viewport, readiness, and refresh interval
still come from that dashboard. **All dashboards referenced by a shared BIN must
have identical width and height**, because a raw buffer cannot signal dimension
changes. Rotation and time-of-day schedules both support all formats. For example,
a shared `display.bin` can rotate every five minutes while the same profiles
publish their own color PNGs.

Request the stable URL `/local/dashboard.bin` or `/local/dashboard.bmp` just like
PNG, with client caching disabled/revalidated. The web UI converts the published
file to PNG for its preview without changing the file served to your client.
BIN previews become available after a successful render in the current app
session; settings changes or restarts queue enabled outputs for a fresh capture.

For standalone/initial options, see [`monochrome-options.json`](../examples/monochrome-options.json).
After import, use **Open Web UI** to edit formats along with other settings.

## Dashboard settings / initial options

```yaml
source_type: html
source: /homeassistant/dashboard/dashboard.html
base_url: http://homeassistant:8123
ha_dashboard_path: /lovelace/0
ha_access_token: ""
width: 1600
height: 1200
filename: dashboard.png
output_format: png
mono_threshold: 128
interval_seconds: 300
render_delay_ms: 2000
timeout_seconds: 60
ready_selector: ""
timezone: America/Toronto
```

| Option | Meaning |
| --- | --- |
| `source_type` | `html` (default) for a local HTML file/web page, or `home_assistant` for an authenticated HA dashboard. |
| `source` | In HTML mode, an absolute local path inside `/homeassistant`, or a fully qualified HTTP(S) URL. Ignored in Home Assistant mode. |
| `base_url` | Reachable HTTP(S) origin for local HTML or native HA dashboards. No path, credentials, query, or fragment. Ignored for HTML URL sources. |
| `ha_dashboard_path` | In Home Assistant mode, a dashboard/view path such as `/home/overview`, `/lovelace/0`, or `/dashboard-office/main`. Full URLs must match `base_url`'s origin. |
| `ha_access_token` | Long-lived access token for Home Assistant mode. Stored privately in app data. Never put it in a URL. Not supplied to HTML sources. |
| `width`, `height` | Exact output dimensions, 1–8192 each; at most 33,554,432 total pixels. |
| `filename` | Stable basename with an extension matching `output_format`: `.png`, `.bin`, or `.bmp`. No directories; always written in `www`. |
| `output_format` | `png` (default), `bin` (1-bit packed buffer), or `bmp` (1-bit monochrome BMP). |
| `mono_threshold` | Brightness cutoff, 0–255; default 128. Pixels below it become black, others white. Ignored for PNG. |
| `interval_seconds` | Start-to-start refresh interval, 10–86400 seconds. Slow renders skip missed intervals. |
| `render_delay_ms` | Extra settling time after page load and optional readiness, 0–60000 ms. |
| `timeout_seconds` | Total capture deadline including browser startup and image conversion, 5–300 seconds. Must exceed the settling delay. |
| `ready_selector` | Optional CSS selector that must become visible before capture. HA mode also waits automatically for its connected dashboard/view, even when this is empty. |
| `timezone` | IANA timezone for browser dates and times, e.g. `America/Toronto` or `Europe/London`. |

These options initialize Default once. Thereafter, edit these fields through
**Open Web UI** and save; no restart is needed. Edits to source HTML and assets
are picked up automatically on the next render. **Render now** queues an immediate
render. Restarting queues all enabled outputs.

## Home Assistant dashboards

1. In the web UI, choose **Source type → Home Assistant dashboard**.
2. Set **Home Assistant base URL** to an address reachable from the app, normally
   `http://homeassistant:8123`. Use the final address if your server redirects.
3. Open the desired dashboard and view in Home Assistant. Copy its path into
   **Dashboard path or URL**, for example `/dashboard-office/main`.
   The built-in Home dashboard uses `/home/overview` on recent HA versions;
   older Overview dashboards commonly use `/lovelace/0`. Use your actual path.
4. In your HA user profile, open **Security → Long-lived access tokens**, create a
   token, and paste it into **Long-lived access token**. Its user must be able to
   view that dashboard and its entities. Save, then select **Render now**.

This supports the built-in Home dashboard and Lovelace dashboards, including
named views, numeric view indexes, subviews, and custom cards. The capture includes
the dashboard's normal navigation and styling. It does not change your HA dashboard.
Each capture uses a fresh browser session, authenticates, waits for the live HA
connection and selected view, then applies the settling delay and waits for fonts
and visible images, including images inside cards' shadow DOM. Offscreen lazy images
do not delay the capture. Increase the settling delay or add a ready selector for custom
cards that fetch additional data. Switching source type clears the previous selector.
Bad tokens, missing views, redirects to a different dashboard, and capture failures
retain the last successful image instead of publishing a login page or fallback view.

Tokens are stored in `/data/dashboards.json` with owner-only file permissions and
are never returned by the settings/status APIs or printed in logs. The password
field is blank after saving; **Token stored** means leave it unchanged to keep the
saved token. Enter a new token to replace it. Re-enter a token when duplicating a
profile or changing its base URL. Authentication is scoped to that exact HA origin;
it is not attached to third-party resources or injected into HTML-mode sources.
Back up the app's private data together with its settings.

Native HA profiles work in the same rotations and daily/weekly schedules as HTML
profiles. A shared filename can alternate between your HTML dashboard and an HA
dashboard without changing the client's URL. See the credential-free
[`home-assistant-options.json`](../examples/home-assistant-options.json) example
for standalone or initial options; subsequent changes belong in **Open Web UI**.

Implementation uses HA's [frontend token storage](https://github.com/home-assistant/frontend/blob/dev/src/common/auth/token_storage.ts)
and its [long-lived-token authentication](https://contributors.home-assistant.io/core/internals/auth-api/).
Frontend markup can change between HA releases; readiness failures are reported
instead of overwriting a successful image.

## Local HTML and Home Assistant APIs

The browser first connects to a private path under `base_url` to establish the real
network origin, then replaces that page with the local UTF-8 HTML. A 404 response
for this initial private path is expected and ignored. If Chromium rejects an empty
error response, the app uses the origin's landing page instead. The HTML is injected only
inside the browser; it is not uploaded or publicly hosted. This gives it the same
origin as Home Assistant, so `window.location.origin` and `fetch("/api/...")` work
as expected, including Chromium's Local Network Access checks. Relative assets
are read from the HTML's directory; absolute paths such as `/local/icon.svg` are
requested from `base_url`.

Local sources require a reachable `base_url`, even if the HTML itself is static.
If it redirects to a different origin, configure the final origin directly.

Keep source HTML containing credentials in `dashboard/`, **outside `www/`**.
Only the resulting image needs to be public. HTML that calls HA APIs must supply its
own authentication. An HTML-mode URL must render without an interactive login;
choose **Home Assistant dashboard** mode to authenticate and capture a native HA view.

Use only HTML and URLs you trust. The Chromium container has write access to the
Home Assistant configuration directory. Only 64-bit ARM and x86-64 are supported.

## Waiting for live data

The default waits for page load, two seconds of settling, fonts, and HTML images.
For reliable asynchronous data, mark the page ready only after successful loading:

```javascript
await loadDashboardData();
document.body.dataset.ready = "true";
```

Then set:

```yaml
ready_selector: 'body[data-ready="true"]'
```

For the existing Focus/Schedule HTML, the visible selector
`#connection-status:text-is("SYNCED")` can gate capture on successful API loading.
A selector must become visible; attaching it to a hidden element will time out.

A timeout, HTTP error, failed image load, or write failure preserves the previous
image. The renderer cannot infer whether an application intentionally displays an
error message; use the readiness marker to distinguish successful data loading.
External CSS and script failures can also leave a page partly styled unless your
readiness logic detects them.

## Polling the same URL

The image is rendered on the app's schedule, independently of image requests.
Consumers can repeatedly fetch the exact same URL. Request revalidation or bypass
the consumer's cache so that it does not keep displaying a cached image:

```javascript
const response = await fetch("/local/dashboard.png", { cache: "no-store" });
const imageBlob = await response.blob();
```

For a simple HTTP client:

```sh
curl --fail -H 'Cache-Control: no-cache' \
  http://YOUR_HOME_ASSISTANT:8123/local/dashboard.png -o dashboard.png
```

Home Assistant controls the HTTP headers on `/local/`; this app cannot change
them. A client or proxy that ignores revalidation may need its own cache disabled.
Files in `www`, including all output formats, are accessible without Home Assistant login.

## Troubleshooting

- **HTML has data but the PNG does not:** use version 1.0.2 or later. Earlier
  versions could trigger Chromium's local-network restrictions when loading
  private HTML, blocking API calls. Also check that the private `source` file is
  the same version as the HTML viewed in your browser. A browser may retain an
  older HTML or PNG because Home Assistant serves `/local/` with cache headers;
  force a fresh fetch. `SYNCED` only means the HTML's data-loading code reported
  success; check its response parsing if it reports empty lists unexpectedly.
- **Local source file does not exist:** `source` is a path inside the app container.
  `/homeassistant` is the mounted Home Assistant configuration folder. For example,
  a file at `/root/homeassistant/dashboard/dashboard.html` in your terminal is
  `/homeassistant/dashboard/dashboard.html` inside the app. A file under
  `/root/local_apps/` is in a separate directory that this app does not mount.
  Copy the HTML and its relative assets into the Home Assistant configuration
  folder and set `source` to that location under `/homeassistant`. The startup log
  and missing-file error show the configured path.
- **Timeout waiting for ready_selector:** temporarily set `ready_selector: ""`,
  restart, and inspect the resulting PNG to see the page's state. This diagnostic
  capture may include loading or error content. The Focus/Schedule selector
  `#connection-status:text-is("SYNCED")` only matches a successful data refresh;
  `PREVIEW`, `LOADING`, `PARTIAL`, and `ERROR` do not match. Fix the underlying
  data problem before restoring the selector. Observed HTTP 401/403 responses in
  the log indicate authentication or permission errors in page resources/API calls.
- **Other capture timeouts:** version 1.0.1 identifies the stage (page load, fonts,
  images, screenshot, or browser startup/cleanup). Check that resource or step
  before increasing `timeout_seconds`. Network and JavaScript error counts are
  included without response bodies, URLs, or script error messages.
- **404 image:** check the app log; no image exists until the first successful
  render. Restart Core if `www` was just created.
- **Cannot load HA:** `homeassistant` resolves inside the Supervisor network.
  For standalone Docker use a LAN hostname/IP reachable from that container.
  `localhost` refers to the renderer container itself.
- **TLS errors:** use a certificate trusted by Chromium; certificate verification
  is enabled.
- **Blank or incomplete content:** set a readiness selector, raise the timeout, or
  check the dashboard's API calls, fonts, CSS, and scripts.
- **Wrong date/time:** set `timezone`.
- **Unexpected crop:** make your HTML fit the requested viewport. The existing
  Inky dashboard is fixed at 1600 × 1200; changing the output dimensions does not
  automatically resize its CSS layout.
- **Stale image:** inspect logs for failed renders and check consumer/proxy caching.

## References

- [Home Assistant app repositories](https://contributors.home-assistant.io/apps/guides/repository/)
- [Home Assistant app installation](https://contributors.home-assistant.io/apps/first-app/)
- [App configuration and directory mappings](https://contributors.home-assistant.io/apps/reference/configuration/)
- [Home Assistant ingress](https://contributors.home-assistant.io/apps/guides/ingress/)
- [Home Assistant static files](https://www.home-assistant.io/integrations/http/#hosting-files)
- [Microsoft BMP storage and file headers](https://learn.microsoft.com/en-us/windows/win32/gdi/bitmap-storage)
- [Playwright screenshots](https://playwright.dev/python/docs/screenshots)
- [Playwright container requirements](https://playwright.dev/python/docs/docker)
