# 0014. Cards wait for Home Assistant's element registry

- Status: Accepted
- Date: 2026-12-27

## Context
The bundle is added with `add_extra_js_url`, so Home Assistant puts it into the page head. On a first load (empty browser cache) the bundle ran about 20 ms after the page started and defined the cards in the browser's native registry. About 150 ms later Home Assistant's frontend installed its scoped element registry and replaced `window.customElements`; its `get` and `whenDefined` do not see what was defined before. Every card showed „Konfigurationsfehler“ until a reload, when the registry was already installed at that point. Reproduced 5 of 5 fresh loads with a real instance and an empty browser profile.

## Decision
`main.ts` defines the panel and the cards at once, unless the page contains `<home-assistant>` and `ha-card` is not defined yet; then it waits for `ha-card`, which the frontend defines through its own registry. No resource entry and no change on the Python side.
