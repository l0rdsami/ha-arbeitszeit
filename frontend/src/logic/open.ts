import type { Hass } from "../types";

const PATH = "/arbeitszeit";

export const canOpen = (hass: Hass) =>
  !!hass.panels?.arbeitszeit &&
  location.pathname.split("/")[1] !== "arbeitszeit";

export function openPanel(e: MouseEvent) {
  const onButton = e.composedPath().some((n) => n instanceof HTMLButtonElement);
  if (onButton || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault();
  history.pushState(null, "", PATH);
  window.dispatchEvent(
    new CustomEvent("location-changed", { detail: { replace: false } }),
  );
}
