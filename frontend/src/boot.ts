const booting =
  document.querySelector("home-assistant") !== null &&
  customElements.get("ha-card") === undefined;
export function whenBooted(define: () => void) {
  if (booting) void customElements.whenDefined("ha-card").then(define);
  else define();
}
export function defineElement(tag: string, element: CustomElementConstructor) {
  whenBooted(() => {
    if (!customElements.get(tag)) customElements.define(tag, element);
  });
}
