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

type Forms = { one?: string; two?: string; few?: string; other: string };

function pick(forms: Forms, form: Intl.LDMLPluralRule): string {
  return (form in forms && forms[form as keyof Forms]) || forms.other;
}

/** Picks a message's plural form for a count, then fills it: {count} is the count. */
export function plural(forms: Forms, count: number, values: Record<string, string | number> = {}): string {
  return format(pick(forms, new Intl.PluralRules(getMessages().locale).select(count)), { count, ...values });
}

/** 18 → "18th", in the interface language. */
export function ordinal(n: number): string {
  const m = getMessages();
  return format(pick(m.ordinal, new Intl.PluralRules(m.locale, { type: "ordinal" }).select(n)), { n });
}

/** ["14th", "15th", "18th"] → "14th, 15th, 18th", in the interface language. */
export function list(items: string[]): string {
  return new Intl.ListFormat(getMessages().locale, { style: "short", type: "unit" }).format(items);
}
