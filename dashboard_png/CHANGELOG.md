# Changelog

## 1.3.0

- Add per-dashboard and shared-output format selection: original full-color PNG, 1-bit packed BIN, or 1-bit monochrome BMP, for HTML and native HA sources.
- Convert monochrome pixels using an adjustable grayscale threshold (default 128, no dithering); composite transparency onto white.
- Pack BIN top to bottom, MSB first, with 1 = white and 0 = black; encode BMP with a black/white palette and standard row padding.
- Add an 800 × 480 viewport preset: 48,000 bytes for BIN or 48,062 bytes for BMP including headers and palette.
- Preview the actual monochrome files and report published byte counts. Keep existing PNG settings and atomic failure-preserving publication.
- Support both rotation and time-of-day schedules with independent output formats; require matching viewport dimensions for shared raw buffers.
- Include the encoder and pinned Pillow dependency in the Docker build, with byte-level, decoding, scheduler, API, and real-browser regression checks.

## 1.2.1

- Include `ha_dashboard.py` in the Docker build context; the prior allowlist excluded it and prevented 1.2.0 from building.
- Add a packaging regression check for every Dockerfile COPY input and its build-context allowlist entries.

## 1.2.0

- Add a per-profile source selector for HTML files/web pages or authenticated Home Assistant dashboards.
- Configure a Home Assistant dashboard/view path and long-lived access token; support Lovelace views and the built-in Home dashboard.
- Wait for live HA connection, selected view, fonts, and visible shadow-DOM images before capturing; preserve the prior PNG on authentication, wrong-view, and loading errors.
- Keep tokens in private app data, redact them from settings APIs, and isolate authentication to the configured HA origin in a fresh browser context.
- Allow HTML and HA profiles to share existing rotations and time-of-day schedules; preserve existing profiles as HTML on upgrade.
- Add configuration, credential storage, authenticated browser, and source-selector UI regression tests.

## 1.1.0

- Add a Home Assistant ingress UI with dashboard selection, creation, duplication, settings, previews, and immediate rendering.
- Run multiple dashboard configurations and independent PNG refresh schedules in one installation.
- Add shared image outputs with ordered rotations or timezone-aware daily/weekly switch times.
- Preserve rotation position across restarts, validate filename ownership and references, and prevent outdated captures from publishing after edits or schedule changes.
- Import existing options into Default once and persist configuration in private app data; later changes use Open Web UI.
- Keep a single render worker, preserve successful images on failure, and add scheduler, API, migration, and real-browser UI coverage.

## 1.0.2

- Fix Chromium blocking Home Assistant API requests from privately rendered local HTML: establish the real base URL origin before injecting the HTML.
- Keep private HTML and assets inside the browser, preserve relative asset paths, and reject redirects to another origin.
- Add a browser regression test for same-origin API access through a LAN-style hostname.

## 1.0.1

- Identify the exact capture stage on timeout, including readiness, fonts, and images.
- Report HTTP error codes and network/JavaScript failure counts without logging credentials or page content.
- Check local source files before starting Chromium and distinguish missing files, directories, and paths outside the mount.
- Log the configured local path, timeout, and whether readiness checking is enabled at startup.

## 1.0.0

- Scheduled Chromium rendering of local HTML or HTTP(S) pages.
- Configurable PNG dimensions and a stable filename in Home Assistant www.
- Atomic updates, bounded rendering, graceful shutdown, and retries.
