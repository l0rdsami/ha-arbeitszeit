import type { LitElement } from "lit";
import { ArbeitszeitDetectionCard } from "./detection";
import { editorFor, type Switch } from "./editor";
import { ArbeitszeitReviewsCard } from "./reviews";
import { ArbeitszeitSessionsCard } from "./sessions";
import { ArbeitszeitSummaryCard } from "./summary";
import { ArbeitszeitWeekCard } from "./week";
interface Definition {
  tag: string;
  card: typeof LitElement;
  name: string;
  description: string;
  switches: Switch[];
}
const DEFINITIONS: Definition[] = [
  {
    tag: "arbeitszeit-summary",
    card: ArbeitszeitSummaryCard,
    name: "Arbeitszeit: Übersicht",
    description: "Heute, Woche und Saldo auf einen Blick.",
    switches: [
      { name: "show_today", label: "Heute anzeigen", fallback: true },
      { name: "show_week", label: "Woche anzeigen", fallback: true },
      { name: "show_balance", label: "Saldo anzeigen", fallback: true },
    ],
  },
  {
    tag: "arbeitszeit-week",
    card: ArbeitszeitWeekCard,
    name: "Arbeitszeit: Woche",
    description: "Balken je Tag mit Soll-Linie und Einsatz-Anrechnung.",
    switches: [
      {
        name: "show_einsatz",
        label: "Einsatz-Anrechnung anzeigen",
        fallback: true,
      },
    ],
  },
  {
    tag: "arbeitszeit-sessions",
    card: ArbeitszeitSessionsCard,
    name: "Arbeitszeit: Sitzungen",
    description: "Sitzungen der Woche, bearbeiten und löschen.",
    switches: [
      { name: "show_breaks", label: "Pausen anzeigen", fallback: true },
    ],
  },
  {
    tag: "arbeitszeit-reviews",
    card: ArbeitszeitReviewsCard,
    name: "Arbeitszeit: Offene Fragen",
    description: "Erkannte Sitzungen und Pausenfragen beantworten.",
    switches: [
      {
        name: "hide_when_empty",
        label: "Ausblenden, wenn nichts offen ist",
        fallback: false,
      },
    ],
  },
  {
    tag: "arbeitszeit-detection",
    card: ArbeitszeitDetectionCard,
    name: "Arbeitszeit: Erkennung",
    description:
      "Urteil, Gründe und Signale der Erkennung (aktualisiert sich alle 60 s).",
    switches: [
      { name: "show_signals", label: "Signale anzeigen", fallback: true },
    ],
  },
];
interface CustomCardEntry {
  type: string;
  name: string;
  description: string;
  preview: boolean;
}
const registry = ((
  window as unknown as {
    customCards?: CustomCardEntry[];
  }
).customCards ??= []);
for (const def of DEFINITIONS) {
  const editorTag = `${def.tag}-editor`;
  if (!customElements.get(editorTag))
    customElements.define(editorTag, editorFor(def.switches));
  if (customElements.get(def.tag)) continue;
  customElements.define(
    def.tag,
    class extends (def.card as typeof ArbeitszeitSummaryCard) {
      static getConfigElement() {
        return document.createElement(editorTag);
      }
      static getStubConfig() {
        return { type: `custom:${def.tag}` };
      }
    },
  );
  registry.push({
    type: def.tag,
    name: def.name,
    description: def.description,
    preview: false,
  });
}
