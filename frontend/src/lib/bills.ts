// How a Bill is named and described in the interface: its number, status and stages.
import type { BillBrief, BillStage } from "./api";
import { formatShortDate } from "./dates";
import { format, getMessages } from "./messages";

const m = getMessages();

/** "Lok Sabha Bill No. 158 of 2026", "Rajya Sabha Bill No. LIV of 2024" */
export function billNumber(bill: Pick<BillBrief, "house" | "number" | "year">): string {
  return format(m.bill.number, { house: m.house[bill.house], number: bill.number, year: bill.year });
}

/** "Pending", "Passed by both Houses", or a note that the official entries disagree. */
export function billStatus(bill: Pick<BillBrief, "status">): string {
  return bill.status === null ? m.bill.statusUnclear : m.bill.statuses[bill.status];
}

/** "Introduced in the Rajya Sabha", "Passed by the Lok Sabha", "Assented to by the President" */
export function stageTitle(stage: BillStage): string {
  if (stage.stage === "assented") return m.bill.stage.assented;
  return format(m.bill.stage[stage.stage], { house: stage.house ? m.house[stage.house] : "" });
}

/** A stage's date; for one with none, whether the Bill is past it (the source gives no date) or has not reached it. */
export function stageDate(stages: BillStage[], index: number): string {
  const date = stages[index].date;
  if (date !== null) return formatShortDate(date);
  return stages.slice(index + 1).some((later) => later.date !== null) ? m.bill.noDate : m.bill.notReached;
}
