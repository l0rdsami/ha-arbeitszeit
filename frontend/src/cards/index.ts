import type { LitElement } from "lit";
import { ArbeitszeitDetectionCard } from "./detection";
import { editorFor } from "./editor";
import { ArbeitszeitSessionsCard } from "./sessions";
import { ArbeitszeitSummaryCard } from "./summary";
import { ArbeitszeitWeekCard } from "./week";
interface Definition {
  tag: string;
  card: typeof LitElement;
  name: string;
  description: string;
  switches: Record<string, string>;
}
const DEFINITIONS: Definition[] = [
  {
    tag: "arbeitszeit-summary",
    card: ArbeitszeitSummaryCard,
    name: "Arbeitszeit: Übersicht",
    description: "Heute, Woche und Saldo auf einen Blick.",
    switches: {
      show_today: "Heute anzeigen",
      show_week: "Woche anzeigen",
      show_balance: "Saldo anzeigen",
    },
  },
  {
    tag: "arbeitszeit-week",
    card: ArbeitszeitWeekCard,
    name: "Arbeitszeit: Woche",
    description: "Balken je Tag mit Soll-Linie und Einsatz-Anrechnung.",
    switches: {
      show_einsatz: "Einsatz-Anrechnung anzeigen",
    },
  },
  {
    tag: "arbeitszeit-sessions",
    card: ArbeitszeitSessionsCard,
    name: "Arbeitszeit: Sitzungen",
    description: "Sitzungen der Woche, bearbeiten und löschen.",
    switches: {
      show_breaks: "Pausen anzeigen",
    },
  },
  {
    tag: "arbeitszeit-detection",
    card: ArbeitszeitDetectionCard,
    name: "Arbeitszeit: Erkennung",
    description:
      "Urteil, Gründe und Signale der Erkennung (aktualisiert sich alle 60 s).",
    switches: {
      show_signals: "Signale anzeigen",
    },
  },
];
interface CustomCardEntry {
  type: string;
  name: string;
  description: string;
  preview: boolean;
}
export function defineCards() {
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
}
