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

const plurals = new Intl.PluralRules(getMessages().locale);

/** Picks the one/other form of a message for a count, and fills {count}. */
export function plural(forms: { one: string; other: string }, count: number): string {
  return format(plurals.select(count) === "one" ? forms.one : forms.other, { count });
}

const conjunction = new Intl.ListFormat(getMessages().locale, { type: "conjunction" });

/** ["a", "b"] → "a and b" */
export function list(items: string[]): string {
  return conjunction.format(items);
}
