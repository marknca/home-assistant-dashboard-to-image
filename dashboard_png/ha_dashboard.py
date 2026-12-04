"""Authenticate an isolated browser and wait for a configured Lovelace view."""
from __future__ import annotations

import json
import time
from urllib.parse import unquote, urlsplit

from renderer import RenderError, ha_dashboard_url, ha_origin, origin_key


def browser_storage(config):
    # Match HA frontend's token storage and its JS library's long-lived-token auth.
    # This is an ephemeral context, scoped to the exact HA origin; it is never
    # injected into third-party frames or written to a browser profile on disk.
    origin = ha_origin(config.base_url)
    tokens = {"hassUrl": origin, "clientId": None, "access_token": config.ha_access_token,
              "refresh_token": "", "expires_in": 3600, "expires": int(time.time() * 1000) + 3600000}
    return {"cookies": [], "origins": [{"origin": origin, "localStorage": [
        {"name": "hassTokens", "value": json.dumps(tokens)}]}]}


async def load_dashboard(page, context, config, progress):
    target = ha_dashboard_url(config.base_url, config.ha_dashboard_path)
    progress.stage = "Home Assistant authentication"
    # Validate directly before frontend startup; do not follow redirects carrying
    # credentials and never set a global Authorization header on the browser.
    response = await context.request.get(ha_origin(config.base_url) + "/api/", headers={
        "Authorization": "Bearer " + config.ha_access_token,
    }, max_redirects=0, timeout=config.timeout_seconds * 1000)
    try:
        if response.status in (401, 403):
            raise RenderError("Home Assistant rejected the access token. Check the token and its user's permissions.")
        if 300 <= response.status < 400:
            raise RenderError("Home Assistant redirected the authentication check. Configure its final base URL directly.")
        if response.status != 200:
            raise RenderError(f"Home Assistant authentication check returned HTTP {response.status}.")
    finally:
        await response.dispose()

    progress.stage = "Home Assistant page loading"
    response = await page.goto(target, wait_until="domcontentloaded")
    if origin_key(page.url) != origin_key(target):
        raise RenderError("Home Assistant redirected to another origin. Configure its final base URL directly.")
    if response is not None and not response.ok:
        raise RenderError(f"The Home Assistant dashboard returned HTTP {response.status}.")
    progress.stage = "Home Assistant connection and dashboard readiness"
    await page.wait_for_function("""() => {
        const hass = document.querySelector('home-assistant')?.hass;
        return Boolean(hass?.connected && hass.states && hass.config);
    }""")
    # Both custom Lovelace dashboards and HA's built-in Home dashboard use hui-root.
    root = page.locator("home-assistant hui-root").first
    await root.wait_for(state="visible")
    view = root.locator("hui-view").first
    await view.wait_for(state="visible")
    # HA may silently fall back to Overview or the first view for a mistyped URL.
    # Reject that result instead of publishing the wrong dashboard as a success.
    wanted = unquote(urlsplit(target).path).strip("/").split("/")
    actual = unquote(urlsplit(page.url).path).strip("/").split("/")
    if origin_key(page.url) != origin_key(target) or actual[0] != wanted[0]:
        raise RenderError("Home Assistant opened a different dashboard. Check the dashboard path and user access.")
    if len(wanted) > 1 and wanted[1]:
        valid = await root.evaluate("""(root, requested) => {
            const views = root.lovelace?.config?.views;
            if (!Array.isArray(views)) return false;
            const byPath = views.findIndex(view => view.path === requested);
            const index = byPath >= 0 ? byPath : views.findIndex((view, i) => String(i) === requested);
            return index >= 0 && root.shadowRoot?.querySelector('hui-view')?.index === index;
        }""", wanted[1])
        if not valid:
            raise RenderError("The configured Home Assistant view did not load. Check its path and user access.")


# Cards contain images inside open shadow roots. Only viewport images need to
# load; offscreen lazy images must not stall a fixed-size screenshot forever.
VISIBLE_IMAGES = """() => {
    const images = [];
    function visit(root) {
        for (const element of root.querySelectorAll('*')) {
            if (element.localName === 'img') {
                const rect = element.getBoundingClientRect();
                const style = getComputedStyle(element);
                if (rect.width && rect.height && rect.bottom > 0 && rect.right > 0 &&
                    rect.top < innerHeight && rect.left < innerWidth && style.visibility !== 'hidden') images.push(element);
            }
            if (element.shadowRoot) visit(element.shadowRoot);
        }
    }
    visit(document);
    return images;
}"""


async def wait_for_images(page):
    await page.wait_for_function(f"() => ({VISIBLE_IMAGES})().every(image => image.complete)")
    if not await page.evaluate(f"() => ({VISIBLE_IMAGES})().every(image => image.naturalWidth > 0)"):
        raise RenderError("A Home Assistant dashboard image failed to load.")
