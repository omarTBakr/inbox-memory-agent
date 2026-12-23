// One handled email, as the API returns it, and the words and colours used for it.

export type Label = "ignore" | "notify" | "respond";
export type Item = {
  id: string;
  created_at: string;
  stage: string;
  email: { author: string; subject: string; email_thread: string; folder?: "inbox" | "spam" };
  classification: Label;
  reasoning: string;
  notification: { warnings?: string[]; escalation?: string | null } | null;
  rating: "up" | "down" | null;
  corrected_label: Label | null;
  comment: string | null;
  applied: { memory: string; label?: string; name?: string; version?: number }[];
  digest_sent: boolean;
  trace_id: string | null;
  moved_to_inbox: boolean;
  reply: { to: string; subject: string; content: string } | null;
  reply_status: string | null;
  meeting: { subject: string; start: string; end: string; timezone: string } | null;
  event_id: string | null;
  trajectory: { role: string; content: string }[] | null;
};

export const LABELS: Label[] = ["ignore", "notify", "respond"];
export const COLOR: Record<Label, string> = { ignore: "gray", notify: "blue", respond: "teal" };
export const DECISION: Record<Label, string> = { ignore: "Ignored", notify: "Told you", respond: "Wrote a reply" };
export const REPLY: Record<string, { color: string; text: string }> = {
  creating: { color: "gray", text: "saving draft" },
  waiting: { color: "yellow", text: "waiting for you" },
  draft: { color: "blue", text: "draft in Gmail" },
  sending: { color: "gray", text: "sending" },
  sent: { color: "green", text: "reply sent" },
  discarding: { color: "gray", text: "discarding" },
  discarded: { color: "gray", text: "reply discarded" },
  failed: { color: "red", text: "draft not saved" },
  gone: { color: "gray", text: "draft no longer in Gmail" },
  unknown: { color: "red", text: "check your Sent folder" },
};

export const currentLabel = (item: Item): Label => item.corrected_label ?? item.classification;

export function sender(author: string) {
  const name = author.replace(/<.*>/, "").replace(/"/g, "").trim();
  const address = author.match(/<(.+?)>/)?.[1] ?? author;
  return { name: name || address, address };
}

export function meetingTime(m: NonNullable<Item["meeting"]>) {
  const format = (date: string, options: Intl.DateTimeFormatOptions) =>
    new Date(date).toLocaleString(undefined, { timeZone: m.timezone, ...options });
  return `${format(m.start, { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })}`
    + `–${format(m.end, { hour: "2-digit", minute: "2-digit" })} (${m.timezone})`;
}

// The agent's steps, read from the saved run: [called tool({...})] and [tool returned] text.
const TOOL: Record<string, string> = {
  search_memory: "Searched its memory",
  manage_memory: "Saved a fact",
  check_calendar_availability: "Checked the calendar",
  schedule_meeting: "Checked a meeting time",
};
export function steps(item: Item): { title: string; result: string }[] {
  const found: { title: string; result: string }[] = [];
  for (const turn of (item.trajectory ?? []).slice(2)) {
    const name = turn.content.match(/^\[(\w+) returned\] /)?.[1];
    if (!name || !TOOL[name]) continue;
    const result = turn.content.slice(name.length + 12).trim();
    found.push({ title: TOOL[name], result: name === "search_memory" && /^(\[\])?$/.test(result) ? "Nothing about this yet" : result });
  }
  return found;
}
