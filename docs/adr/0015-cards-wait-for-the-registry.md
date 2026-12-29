# 0015. Cards wait for Home Assistant's element registry

[0024](0024-removals.md) supersedes the decision about dashboard registration and early script injection.

- Status: Superseded by [0026](0026-fewer-figures.md)
- Date: 2026-12-26

## Context
The bundle is added with `add_extra_js_url`, so Home Assistant puts it into the page head. On a first load (empty browser cache) the bundle ran about 20 ms after the page started and defined the cards in the browser's native registry. About 150 ms later Home Assistant's frontend installed its scoped element registry and replaced `window.customElements`; its `get` and `whenDefined` do not see what was defined before. Every card showed „Konfigurationsfehler“ until a reload, when the registry was already installed at that point. Reproduced 5 of 5 fresh loads with a real instance and an empty browser profile.

## Decision
Every custom element of the bundle waits: the panel, the cards and their editors, and the inner parts (status bar, day entry, week booking, week menu, balance, session editor). `boot.ts` offers `whenBooted` and `defineElement`; if the page contains `<home-assistant>` and `ha-card` is not defined yet, they wait for `ha-card`, which the frontend defines through its own registry. Waiting only for the panel and cards left the inner parts in the native registry, so on a first load the panel frame appeared with empty Start/Stop, day entry, booking and menu. A test lists every element of the bundle from the sources and fails for any that is defined at load time or outside `boot.ts` and the card list. No resource entry and no change on the Python side.
