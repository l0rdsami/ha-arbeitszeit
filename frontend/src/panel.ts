import "./view/confirm-call";
import { css, html, nothing } from "lit";
import {
  formatDay,
  rangeLabel,
  weekdayShort,
  weekdayIndex,
} from "./logic/format";
import { nextOpen } from "./logic/overview";
import { addDays, daysBetween, isCurrentWeek } from "./logic/week";
import type {
  EinsatzQuestion,
  OpenGap,
  OpenQuestion,
  OverviewData,
  OverviewWeek,
  PendingBreak,
  Planned,
  WeekData,
} from "./types";
import { button, errorBox } from "./view/form";
import { ABSENCE } from "./view/labels";
import "./view/open-calls";
import "./view/status-bar";
import { barStyles } from "./view/status-bar";
import type { ArbeitszeitOverview } from "./view/overview";
import { ArbeitszeitView } from "./view/week-view";
type Screen = "week" | "overview" | "detail";

function ancestors(node: Node): Element[] {
  const parent = node.parentNode ?? (node as ShadowRoot).host;
  const above = parent ? ancestors(parent) : [];
  return node instanceof Element ? [node, ...above] : above;
}

export class ArbeitszeitPanel extends ArbeitszeitView {
  static properties = {
    ...ArbeitszeitView.properties,
    narrow: { type: Boolean, reflect: true },
    _deleting: { state: true },
    _screen: { state: true },
    _list: { state: true },
  };
  declare private _screen: Screen;
  declare private _list?: OverviewData;
  private _home?: string;
  private _tapped?: string;
  private _scrolled: [Element, number][] = [];
  declare narrow: boolean;
  declare private _deleting?: string;
  protected readonly defaultTitle = "Arbeitszeit";
  constructor() {
    super();
    this.narrow = false;
    this._config = { type: "panel" };
    this._screen = "week";
  }
  connectedCallback() {
    super.connectedCallback();
    window.addEventListener("popstate", this._sync);
    window.addEventListener("location-changed", this._sync);
    if (history.state?.arbeitszeit === "detail" && !this._list)
      history.replaceState({ ...history.state, arbeitszeit: "week" }, "");
    this._sync();
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    window.removeEventListener("popstate", this._sync);
    window.removeEventListener("location-changed", this._sync);
  }
  private _sync = () => {
    const screen: Screen = history.state?.arbeitszeit ?? "week";
    const from = this._screen;
    if (screen === from) return;
    this._screen = screen;
    if (screen === "overview") void this._returnToTile();
    if (screen === "week") this._returnHome();
  };
  private _step(screen: Screen) {
    history.pushState({ ...history.state, arbeitszeit: screen }, "");
    this._screen = screen;
  }
  private _toTop() {
    for (const element of ancestors(this)) element.scrollTop = 0;
  }
  private _openOverview() {
    const week = this._data!;
    this._home = isCurrentWeek(week.week_start, week.today)
      ? undefined
      : week.week_start;
    this._step("overview");
    this._toTop();
    this._focusHeading();
  }
  private _focusHeading() {
    void this.updateComplete.then(() =>
      this.renderRoot.querySelector("h1")?.focus({ preventScroll: true }),
    );
  }
  private async _openTile(week: OverviewWeek) {
    this._scrolled = ancestors(this).map((e) => [e, e.scrollTop]);
    this._tapped = week.week_start;
    this._step("detail");
    this._toTop();
    await this._visit(week);
  }
  private async _visit(week: OverviewWeek) {
    if (this._typing() && week.week_start !== this._data!.week_start)
      return this._notice("Erst speichern oder abbrechen.");
    const book =
      !isCurrentWeek(week.week_start, this._list!.today) && week.open_h !== 0;
    await this._openWeek(week.week_start, book);
    if (
      this._screen === "detail" &&
      !this.renderRoot.querySelector("arbeitszeit-week-booking")
    )
      this._focusHeading();
  }
  private async _returnToTile() {
    await this.updateComplete;
    const view = this.renderRoot.querySelector<ArbeitszeitOverview>(
      "arbeitszeit-overview",
    );
    await view?.updateComplete;
    for (const [element, top] of this._scrolled) element.scrollTop = top;
    if (this._tapped) view?.focusWeek(this._tapped);
  }
  private _returnHome() {
    const week = this._data;
    if (!week || this._typing()) return;
    if (this._atWeek(this._home)) return;
    void (this._home ? this._openDate(this._home) : this._openCurrent());
  }
  protected _navExtra() {
    return this._screen === "week"
      ? button("lookback", "Rückblick", () => this._openOverview())
      : nothing;
  }
  private _renderSteps(week: WeekData) {
    if (this._screen !== "detail") return nothing;
    const next = this._list && nextOpen(this._list, week.week_start);
    return html`<div class="az steps">
      ${button("to-overview", "Zurück zum Rückblick", () => history.back())}
      ${
        next
          ? button(
              "next-open",
              `Nächste offene: ${rangeLabel(next.week_start, addDays(next.week_start, 6), week.today)}`,
              () => this._visit(next),
            )
          : nothing
      }
    </div>`;
  }
  protected body(): never {
    throw new Error("the panel renders itself");
  }
  private async _answer(brk: PendingBreak, deduct: boolean) {
    await this._act(() =>
      this.hass!.callWS({
        type: "arbeitszeit/answer_break",
        break_id: brk.id,
        deduct,
      }),
    );
    await this.updateComplete;
    const root = this.renderRoot;
    if (root.querySelector(`[data-break="${brk.id}"]`)) return;
    (
      root.querySelector<HTMLElement>(".questions button") ??
      root.querySelector<HTMLElement>("[data-status]")
    )?.focus();
  }
  private async _reply(question: OpenQuestion, answer: string) {
    await this._act(() =>
      this.hass!.callWS({
        type: "arbeitszeit/answer_question",
        answer,
        session_id: question.session_id,
        asked: question.asked,
      }),
    );
    await this.updateComplete;
    this.renderRoot.querySelector<HTMLElement>("[data-status]")?.focus();
  }
  private async _fill(gap: OpenGap, work: boolean) {
    await this._act(() =>
      this.hass!.callWS({
        type: "arbeitszeit/answer_gap",
        session_id: gap.session_id,
        previous_id: gap.previous_id,
        work,
      }),
    );
    await this.updateComplete;
    this.renderRoot.querySelector<HTMLElement>("[data-status]")?.focus();
  }
  private _renderGap(gap: OpenGap) {
    return html`<div class="line" data-gap=${gap.session_id}>
      <span>${gap.from}–${gap.to} nicht gezählt. War das Arbeit?</span>
      <span class="actions end">
        ${button("war-arbeit", "War Arbeit", () => this._fill(gap, true), "primary")}
        ${button("war-pause", "War Pause", () => this._fill(gap, false))}
      </span>
    </div>`;
  }
  private _renderQuestion(q: OpenQuestion) {
    const away = q.kind === "away";
    return html`<div class="line" data-question=${q.kind}>
      <span
        >${away ? `Weg seit ${q.since}. Arbeitszeit beenden?` : `Arbeitszeit läuft seit ${q.since}. Noch dabei?`}</span
      >
      <span class="actions end">
        ${
          away
            ? html`${button("stop-left", `Als ich gegangen bin (${q.since})`, () => this._reply(q, "stop_left"), "primary")}
              ${button("stop-now", "Jetzt", () => this._reply(q, "stop_now"))}
              ${button("continue", "Weiterarbeiten", () => this._reply(q, "continue"))}`
            : html`${button("continue", "Weiterarbeiten", () => this._reply(q, "continue"), "primary")}
              ${button("stop-now", "Jetzt beenden", () => this._reply(q, "stop_now"))}`
        }
      </span>
    </div>`;
  }
  private async _decide(q: EinsatzQuestion, call: () => Promise<unknown>) {
    await this._act(call);
    await this.updateComplete;
    const root = this.renderRoot;
    if (root.querySelector(`[data-einsatz-question="${q.session_id}"]`)) return;
    const next =
      root.querySelector<HTMLElement>("[data-einsatz-question] button") ??
      root.querySelector<HTMLElement>(`[data-day="${q.date}"]`) ??
      root.querySelector<HTMLElement>("[data-action=menu]");
    next?.focus();
  }
  private async _askDelete(id: string, asking: boolean) {
    this._deleting = asking ? id : undefined;
    await this.updateComplete;
    const wanted = asking ? "cancel-delete" : "delete-einsatz";
    this.renderRoot
      .querySelector<HTMLElement>(
        `[data-einsatz-question="${id}"] [data-action=${wanted}]`,
      )
      ?.focus();
  }
  private async _deleteCall(q: EinsatzQuestion) {
    this._deleting = undefined;
    await this._decide(q, () =>
      this.hass!.callService(
        "arbeitszeit",
        "delete_session",
        { session_id: q.session_id },
        undefined,
        false,
      ),
    );
  }
  private _renderEinsatzQuestion(q: EinsatzQuestion, week: WeekData) {
    const old = daysBetween(q.date, week.today) > 6;
    const date = old ? ` ${formatDay(q.date, week.today)}` : "";
    const span = `${weekdayShort(weekdayIndex(q.date))}${date} ${q.start_time}–${q.end_time}`;
    return html`<div class="line" data-einsatz-question=${q.session_id}>
      <span>Einsatz ${span} ist unbestätigt und zählt noch nicht.</span>
      <span class="actions end">
        <arbeitszeit-confirm-call
          .hass=${this.hass}
          .session=${q.session_id}
          label="Bestätigen"
          cls="primary"
          @az-changed=${() => this._decide(q, async () => {})}
        ></arbeitszeit-confirm-call>
        ${
          this._deleting === q.session_id
            ? html`${button("confirm-delete", "Wirklich löschen", () => this._deleteCall(q), "danger")}
              ${button("cancel-delete", "Nein", () => this._askDelete(q.session_id, false))}`
            : button(
                "delete-einsatz",
                "Löschen",
                () => this._askDelete(q.session_id, true),
                "danger-text",
              )
        }
      </span>
    </div>`;
  }
  private _renderQuestions(week: WeekData) {
    const calls = week.einsatz_questions.filter(
      (q) => q.kind === "unconfirmed",
    );
    const gaps = week.gaps ?? [];
    if (
      !week.pending_breaks.length &&
      !week.question &&
      !gaps.length &&
      !calls.length
    )
      return nothing;
    return html`<section class="box questions az">
      <h2>Offene Fragen</h2>
      ${week.question ? this._renderQuestion(week.question) : nothing}
      ${gaps.map((gap) => this._renderGap(gap))}
      ${calls.map((q) => this._renderEinsatzQuestion(q, week))}
      ${week.pending_breaks.map(
        (b) =>
          html`<div class="line" data-break=${b.id}>
            <span
              >Pause ${formatDay(b.date)} ${b.start_time}–${b.end_time}
              abziehen?</span
            >
            <span class="actions end">
              ${button("deduct", "Ja, abziehen", () => this._answer(b, true), "primary")}
              ${button("keep", "Nein, war Arbeit", () => this._answer(b, false))}
            </span>
          </div>`,
      )}
    </section>`;
  }
  private _renderPlanned({ planned, today }: WeekData) {
    if (!planned?.length) return nothing;
    const line = ({ kind, first, last, days }: Planned) => {
      const until = last === first ? "" : `–${formatDay(last, today)}`;
      return html`<button
        type="button"
        data-planned=${first}
        @click=${() => this._openDate(first)}
      >
        ${ABSENCE[kind] ?? kind} ${formatDay(first, today)}${until} · ${days}
        ${days === 1 ? "Tag" : "Tage"}
      </button>`;
    };
    return html`<section class="box planned az" data-section="planned">
      <h2>Geplant</h2>
      ${planned.map(line)}
    </section>`;
  }
  render() {
    const week = this._data;
    return html`
      <div class="topbar">
        ${
          this._screen === "overview"
            ? html`<button
                type="button"
                class="back"
                data-action="close-overview"
                aria-label="Zurück"
                @click=${() => history.back()}
              >
                ‹
              </button>`
            : html`<ha-menu-button
                .hass=${this.hass}
                .narrow=${this.narrow}
              ></ha-menu-button>`
        }
        <h1 tabindex="-1">
          ${this._screen === "overview" ? "Rückblick" : "Arbeitszeit"}
        </h1>
      </div>
      <main>
        ${
          this._screen !== "week" || this._list
            ? html`<arbeitszeit-overview
                class="box"
                ?hidden=${this._screen !== "overview"}
                .hass=${this.hass}
                @az-overview=${(e: CustomEvent<OverviewData>) =>
                  (this._list = e.detail)}
                @az-open=${(e: CustomEvent<OverviewWeek>) =>
                  this._openTile(e.detail)}
              ></arbeitszeit-overview>`
            : nothing
        }
        <div ?hidden=${this._screen === "overview"}>
          ${week ? this._renderSteps(week) : nothing}
          ${errorBox(this._actionError || this._error)}
          ${
            week
              ? html`<section class="box current">
                    <arbeitszeit-status-bar
                      .hass=${this.hass}
                      .current=${week}
                      .reload=${this._reload}
                      .lock=${this._barLock}
                    ></arbeitszeit-status-bar>
                  </section>
                  ${this._renderQuestions(week)}
                  <arbeitszeit-open-calls
                    .hass=${this.hass}
                    .calls=${week.einsatz_questions.filter((q) => q.kind === "open")}
                    .today=${week.today}
                    .reload=${() => this._load()}
                  ></arbeitszeit-open-calls>
                  <section class="box">${this.view(week)}</section>
                  ${this._renderPlanned(week)}`
              : this._error
                ? nothing
                : html`<p class="meta">Lädt …</p>`
          }
        </div>
      </main>
    `;
  }
  static styles = [
    ...ArbeitszeitView.styles,
    barStyles,
    css`
      :host {
        min-height: 100%;
        background: var(--primary-background-color);
        font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
      }
      .topbar {
        display: flex;
        align-items: center;
        gap: 8px;
        height: 56px;
        padding: 0 12px;
        background: var(--app-header-background-color, var(--primary-color));
        color: var(--app-header-text-color, #fff);
      }
      .back {
        width: 44px;
        height: 44px;
        border: 0;
        background: none;
        color: inherit;
        font-size: 28px;
        cursor: pointer;
      }
      h1 {
        font-size: 20px;
        font-weight: 400;
        margin: 0;
      }
      h2 {
        font-size: 16px;
        margin: 0 0 8px;
      }
      main {
        max-width: 760px;
        margin: 0 auto;
        padding: 16px;
        box-sizing: border-box;
      }
      :host([narrow]) main {
        padding: 8px;
      }
      .box {
        background: var(--card-background-color, #fff);
        border-radius: var(--ha-card-border-radius, 12px);
        box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.2));
        padding: 8px 0 0;
        margin-bottom: 12px;
        overflow: hidden;
      }
      arbeitszeit-open-calls {
        display: block;
      }
      arbeitszeit-overview.box {
        padding: 12px 8px;
      }
      .steps {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 12px;
      }
      .calls .fold,
      .calls .head {
        display: flex;
        width: 100%;
        justify-content: space-between;
        align-items: center;
        gap: 8px;
        text-align: left;
        border: 0;
        background: none;
        padding: 0 4px;
      }
      .calls .call {
        border-top: 1px solid var(--divider-color);
        padding: 4px 0;
      }
      .calls form {
        padding: 4px;
      }
      arbeitszeit-confirm-call {
        display: contents;
      }
      .questions .conflict {
        flex-basis: 100%;
      }
      .calls .done {
        flex-wrap: nowrap;
      }
      .calls .done .head {
        flex: 1;
        min-width: 0;
      }
      .current,
      .calls,
      .questions,
      .planned {
        padding: 12px;
      }
      .az.planned button {
        display: block;
        width: 100%;
        text-align: left;
        border: 0;
        padding: 0 4px;
        background: none;
      }
    `,
  ];
}
