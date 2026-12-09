import { css, html, nothing } from "lit";
import type { DetectionData } from "../types";
import { ArbeitszeitCard, cardStyles } from "./base";

const VERDICT: Record<DetectionData["verdict"], string> = {
  arbeit: "Arbeit",
  pc_aktiv: "PC aktiv",
  unbekannt: "Unbekannt",
  keine_arbeit: "Keine Arbeit",
};
const SIGNALS: Record<string, string> = {
  at_desk: "Am Schreibtisch",
  laptop_online: "Laptop online",
  laptop_in_use: "Laptop in Benutzung",
  pc_active: "PC aktiv",
  start_ok: "Start erlaubt",
};

function yesNo(value: boolean | null | undefined) {
  return value === true ? "Ja" : value === false ? "Nein" : "Unbekannt";
}

export class ArbeitszeitDetectionCard extends ArbeitszeitCard<DetectionData> {
  protected readonly defaultTitle = "Erkennung";
  protected message() {
    return { type: "arbeitszeit/detection" };
  }

  protected body(data: DetectionData) {
    return html`
      <div class="verdict" data-verdict>
        ${VERDICT[data.verdict] ?? data.verdict}
        <span class="meta"
          >${data.mode === "shadow" ? "Schattenmodus" : "Live"}</span
        >
      </div>
      ${
        data.reasons.length
          ? html`<ul class="reasons">
              ${data.reasons.map((r) => html`<li>${r}</li>`)}
            </ul>`
          : nothing
      }
      ${
        this._flag("show_signals")
          ? html`<div class="signals">
                ${Object.entries(SIGNALS).map(
                  ([key, label]) =>
                    html`<div data-signal=${key}>
                      <span class="meta">${label}</span>
                      <strong>${yesNo(data.signals[key])}</strong>
                    </div>`,
                )}
              </div>
              ${
                data.power_w !== null
                  ? html`<p class="meta">
                      Leistung ${data.power_w}
                      W${
                        data.baseline_w !== null
                          ? html` (Grundlast ${data.baseline_w} W)`
                          : nothing
                      }
                    </p>`
                  : nothing
              }`
          : nothing
      }
    `;
  }

  static styles = [
    cardStyles,
    css`
      .verdict {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        font-size: 22px;
        font-weight: 500;
      }
      .reasons {
        margin: 8px 0;
        padding-left: 20px;
      }
      .signals {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
        gap: 8px;
        margin-top: 8px;
      }
      .signals div {
        display: flex;
        flex-direction: column;
      }
    `,
  ];
}
