// Interface text lives in messages/<locale>.json. English only for now; Hindi adds hi.json.
import en from "../../messages/en.json";

export type Messages = typeof en;

export function getMessages(): Messages {
  return en;
}

/** Fills {name} placeholders in a message. */
export function format(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (placeholder, name: string) =>
    name in values ? String(values[name]) : placeholder,
  );
}

const locale = getMessages().locale;
const plurals = new Intl.PluralRules(locale);
const ordinals = new Intl.PluralRules(locale, { type: "ordinal" });
const conjunction = new Intl.ListFormat(locale, { type: "conjunction" });
const whole = new Intl.NumberFormat(locale, { maximumFractionDigits: 0 });

type Forms = { one?: string; two?: string; few?: string; other: string };

function pick(forms: Forms, form: Intl.LDMLPluralRule): string {
  return (form in forms && forms[form as keyof Forms]) || forms.other;
}

/** Picks a message's plural form for a count, then fills it: {count} is the count. */
export function plural(forms: Forms, count: number, values: Record<string, string | number> = {}): string {
  return format(pick(forms, plurals.select(count)), { count, ...values });
}

/** 34720 → "34,720", 117.9 → "118": a number to the nearest whole, as the locale writes it. */
export function formatWhole(n: number): string {
  return whole.format(n);
}

/** Like plural, with {count} written as the locale writes numbers: "34,720 Questions". */
export function pluralCount(forms: Forms, count: number): string {
  return plural(forms, count, { count: formatWhole(count) });
}

/** 18 → "18th", in the interface language. */
export function ordinal(n: number): string {
  return format(pick(getMessages().ordinal, ordinals.select(n)), { n });
}

/** ["a", "b", "c"] → "a, b and c" */
export function list(items: string[]): string {
  return conjunction.format(items);
}
