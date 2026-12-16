import { css } from "lit";
import type { WeekData } from "../types";
import { ArbeitszeitView } from "../view/week-view";
export class ArbeitszeitSessionsCard extends ArbeitszeitView {
  protected readonly defaultTitle = "Sitzungen";
  protected body(week: WeekData) {
    return this.view(week);
  }
  static styles = [
    ...ArbeitszeitView.styles,
    css`
      .card {
        padding: 12px 0 0;
      }
      .title,
      .card > .error,
      .card > .unavailable,
      .card > .meta {
        margin-left: 12px;
        margin-right: 12px;
      }
    `,
  ];
}
