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

/** Picks a message's plural form for a count, then fills it: {count} is the count. */
export function plural(forms: Forms, count: number, values: Record<string, string | number> = {}): string {
  const form = new Intl.PluralRules(getMessages().locale).select(count);
  return format((form in forms && forms[form as keyof Forms]) || forms.other, { count, ...values });
}

/** 18 → "18th", in the interface language. */
export function ordinal(n: number): string {
  const m = getMessages();
  const form = new Intl.PluralRules(m.locale, { type: "ordinal" }).select(n);
  return format((form in m.ordinal && m.ordinal[form as keyof Forms]) || m.ordinal.other, { n });
}
