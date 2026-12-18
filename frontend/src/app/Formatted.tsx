// Fills a message's {name} placeholders with elements, such as links, keeping the
// message's own word order (which differs between languages).
import { Fragment, type ReactNode } from "react";

export function Formatted({ message, values }: { message: string; values: Record<string, ReactNode> }) {
  return message
    .split(/\{(\w+)\}/g)
    .map((part, i) => <Fragment key={i}>{i % 2 === 1 && part in values ? values[part] : part}</Fragment>);
}
