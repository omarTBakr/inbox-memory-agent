// Every email the assistant handled, with its rating and what the feedback changed in memory.
// Rating here has the same effect as the Telegram buttons.

import { ActionIcon, Alert, Badge, Button, Group, Loader, Paper, Stack, Table, Text, Textarea, Title, Tooltip } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { IconCalendar, IconInbox, IconPencil, IconSend, IconThumbDown, IconThumbUp, IconTrash } from "@tabler/icons-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Fragment, useState } from "react";
import { api } from "../api";

type Item = {
  id: string;
  created_at: string;
  stage: string;
  email: { author: string; subject: string; folder?: "inbox" | "spam" };
  classification: string;
  reasoning: string;
  notification: { warnings?: string[] } | null;
  rating: "up" | "down" | null;
  corrected_label: string | null;
  comment: string | null;
  applied: { memory: string; label?: string; name?: string; version?: number }[];
  digest_sent: boolean;
  moved_to_inbox: boolean;
  reply: { to: string; subject: string; content: string } | null;
  reply_status: string | null;
  meeting: { subject: string; start: string; end: string; timezone: string } | null;
  event_id: string | null;
};

const LABELS = ["ignore", "notify", "respond"];
const COLOR: Record<string, string> = { ignore: "gray", notify: "blue", respond: "green" };
const REPLY: Record<string, { color: string; text: string }> = {
  creating: { color: "gray", text: "saving draft" },
  waiting: { color: "yellow", text: "reply waits for you" },
  draft: { color: "blue", text: "draft in Gmail" },
  sending: { color: "gray", text: "sending" },
  sent: { color: "green", text: "reply sent" },
  discarding: { color: "gray", text: "discarding" },
  discarded: { color: "gray", text: "reply discarded" },
  failed: { color: "red", text: "draft not saved" },
  gone: { color: "gray", text: "draft no longer in Gmail" },
  unknown: { color: "red", text: "check your Sent folder" },
};
const showError = (e: Error) => notifications.show({ color: "red", title: "Feedback not saved", message: e.message });

function meetingTime(m: NonNullable<Item["meeting"]>) {
  const format = (date: string, options: Intl.DateTimeFormatOptions) =>
    new Date(date).toLocaleString(undefined, { timeZone: m.timezone, ...options });
  return `${format(m.start, { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })}`
    + `–${format(m.end, { hour: "2-digit", minute: "2-digit" })} (${m.timezone})`;
}

// The reply as it will be sent, with Send / Discard while it waits: same effect as the Telegram buttons.
function ReplyBox({ item, onDone }: { item: Item; onDone: () => void }) {
  const decide = useMutation({
    mutationFn: (action: "send" | "discard") =>
      api.post<{ summary: string; item: Item }>(`/feedback/${item.id}/reply`, { action }),
    onSuccess: (r) => {
      const done = r.item.reply_status === "sent" || r.item.reply_status === "discarded";
      notifications.show({ color: done ? "green" : "yellow", message: r.summary });
    },
    onError: (e) => notifications.show({ color: "red", title: "No answer from the app", message: e.message }),
    onSettled: onDone,
  });
  if (!item.reply) return null;
  return (
    <Paper withBorder p="sm" bg="var(--mantine-color-default-hover)">
      <Stack gap="xs">
        <Text size="xs" c="dimmed">To {item.reply.to} · {item.reply.subject}</Text>
        <Text size="sm" style={{ whiteSpace: "pre-wrap" }}>{item.reply.content}</Text>
        {item.meeting && (
          <Text size="sm">
            <IconCalendar size={14} style={{ verticalAlign: "middle" }} /> {item.meeting.subject}, {meetingTime(item.meeting)}
            {item.event_id ? ": booked" : item.reply_status === "waiting" ? ": booked when you send" : ": not booked"}
          </Text>
        )}
        {item.reply_status === "waiting" && (
          <Group gap="xs">
            <Button size="xs" color="green" leftSection={<IconSend size={14} />} disabled={decide.isPending}
                    loading={decide.isPending && decide.variables === "send"} onClick={() => decide.mutate("send")}>Send</Button>
            <Button size="xs" variant="default" leftSection={<IconTrash size={14} />} disabled={decide.isPending}
                    loading={decide.isPending && decide.variables === "discard"} onClick={() => decide.mutate("discard")}>Discard</Button>
            <Text size="xs" c="dimmed">Saved as a draft in Gmail. If you edit it there, your version is sent.</Text>
          </Group>
        )}
      </Stack>
    </Paper>
  );
}

function CommentBox({ item, onDone }: { item: Item; onDone: () => void }) {
  const [comment, setComment] = useState("");
  const rate = useMutation({
    mutationFn: () => api.post<{ summary: string }>(`/feedback/${item.id}`, { rating: "comment", comment }),
    onSuccess: (r) => {
      notifications.show({ color: "green", message: r.summary });
      onDone();
    },
  });
  return (
    <Paper withBorder p="sm" bg="var(--mantine-color-default-hover)">
      <Stack gap="xs">
        <Textarea size="sm" autoFocus aria-label="Written feedback" placeholder="What should the assistant do differently? (rewrites its instructions)" autosize minRows={2}
                  value={comment} onChange={(e) => setComment(e.currentTarget.value)} />
        <Group>
          <Button size="xs" disabled={!comment} loading={rate.isPending} onClick={() => rate.mutate()}>Apply feedback</Button>
        </Group>
        {rate.error && <Alert color="red">{rate.error.message}</Alert>}
      </Stack>
    </Paper>
  );
}

export function FeedbackPage() {
  const queryClient = useQueryClient();
  const items = useQuery({ queryKey: ["feedback"], queryFn: () => api.get<Item[]>("/feedback?limit=100") });
  const listener = useQuery({ queryKey: ["listener"], queryFn: () => api.get<{ running: boolean; last_error: string | null }>("/feedback/listener"), refetchInterval: 15000 });
  const [open, setOpen] = useState<string | null>(null);
  const [shown, setShown] = useState<string | null>(null);
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["feedback"] });
  const up = useMutation({ mutationFn: (id: string) => api.post<{ summary: string }>(`/feedback/${id}`, { rating: "up" }),
                           onSuccess: (r) => { notifications.show({ color: "green", message: r.summary }); refresh(); },
                           onError: showError });
  const down = useMutation({ mutationFn: (id: string) => api.post<{ summary: string }>(`/feedback/${id}`, { rating: "down" }),
                             onSuccess: (r) => { notifications.show({ message: r.summary }); refresh(); },
                             onError: showError });
  const label = useMutation({
    mutationFn: ({ id, label }: { id: string; label: string }) => api.post<{ summary: string }>(`/feedback/${id}`, { rating: "label", label }),
    onSuccess: (r) => { notifications.show({ color: "green", message: r.summary }); refresh(); },
    onError: showError,
  });
  const notSpam = useMutation({
    mutationFn: (id: string) => api.post<{ summary: string }>(`/feedback/${id}`, { rating: "not_spam" }),
    onSuccess: (r) => { notifications.show({ color: "green", message: r.summary }); refresh(); },
    onError: showError,
  });
  const digest = useMutation({
    mutationFn: () => api.post<{ items: number; messages_sent: number }>("/feedback/digest/send"),
    onSuccess: (r) => notifications.show({ message: r.items ? `${r.items} ignored email(s), ${r.messages_sent} message(s) sent` : "No ignored emails waiting" }),
    onError: (e) => notifications.show({ color: "red", title: "Digest not sent", message: e.message }),
  });
  // one request per row at a time: no double clicks while a rating is being saved
  const busy = (id: string) =>
    (up.isPending && up.variables === id) || (down.isPending && down.variables === id)
    || (label.isPending && label.variables?.id === id) || (notSpam.isPending && notSpam.variables === id);

  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Feedback</Title>
        <Group>
          <Badge color={listener.data?.running ? "green" : "gray"} variant="light">
            Telegram listener {listener.data?.running ? "running" : "off"}
          </Badge>
          <Button variant="light" leftSection={<IconSend size={16} />} loading={digest.isPending} onClick={() => digest.mutate()}>
            Send ignored digest now
          </Button>
        </Group>
      </Group>
      <Text c="dimmed" size="sm">
        Pick the right label (✓ marks the current one) or <IconThumbUp size={14} style={{ verticalAlign: "middle" }} /> to
        confirm: similar emails follow it (episodic memory). <IconPencil size={14} style={{ verticalAlign: "middle" }} /> explains
        what should change (procedural memory). Same buttons as under each Telegram message.
      </Text>
      {listener.data?.last_error && <Alert color="yellow">Listener: {listener.data.last_error}</Alert>}
      {items.isLoading && <Loader />}
      {items.error && (
        <Alert color="red" title="Could not load handled emails">
          {items.error.message}
          <Group mt="sm"><Button size="xs" variant="light" loading={items.isFetching} onClick={() => items.refetch()}>Retry</Button></Group>
        </Alert>
      )}
      {items.data?.length === 0 && <Alert>No handled emails yet: run the samples or your Gmail from Setup → Review.</Alert>}
      {items.data && items.data.length > 0 && (
        <Table.ScrollContainer minWidth={720}>
        <Table verticalSpacing="xs">
          <Table.Thead>
            <Table.Tr><Table.Th>Email</Table.Th><Table.Th>Decision</Table.Th><Table.Th>Feedback</Table.Th><Table.Th>Memory changed</Table.Th></Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {items.data.map((item) => (
              <Fragment key={item.id}>
                <Table.Tr>
                  <Table.Td maw={340}>
                    <Group gap={6} wrap="nowrap">
                      {item.email.folder === "spam" && (
                        <Tooltip label="Found in your Gmail Spam folder: reported at most, never answered">
                          <Badge size="xs" color="orange" variant="outline">{item.moved_to_inbox ? "was spam" : "spam"}</Badge>
                        </Tooltip>
                      )}
                      <Text size="sm" fw={500} lineClamp={1}>{item.email.subject}</Text>
                    </Group>
                    <Text size="xs" c="dimmed" lineClamp={1}>{item.email.author} · {new Date(item.created_at).toLocaleString()}</Text>
                  </Table.Td>
                  <Table.Td>
                    <Tooltip label={item.reasoning} multiline w={360}>
                      <Badge color={COLOR[item.classification]} variant="light">{item.classification}</Badge>
                    </Tooltip>
                    {item.classification === "ignore" && <Text size="xs" c="dimmed">{item.digest_sent ? "in digest" : "digest pending"}</Text>}
                    {item.reply_status && REPLY[item.reply_status] && (
                      <Badge size="xs" mt={4} variant="outline" display="block" w="fit-content"
                             color={REPLY[item.reply_status].color}>{REPLY[item.reply_status].text}</Badge>
                    )}
                    {item.notification?.warnings?.map((w) => <Text key={w} size="xs" c="orange">⚠️ {w}</Text>)}
                  </Table.Td>
                  <Table.Td>
                    <Group gap={4} wrap="nowrap" mb={4}>
                      {LABELS.map((l) => {
                        const current = (item.corrected_label ?? item.classification) === l;
                        return (
                          <Button key={l} size="compact-xs" color={COLOR[l]} variant={current ? "filled" : "default"}
                                  aria-pressed={current} disabled={busy(item.id)}
                                  loading={label.isPending && label.variables?.id === item.id && label.variables.label === l}
                                  onClick={() => label.mutate({ id: item.id, label: l })}>
                            {current ? "✓ " : ""}{l}
                          </Button>
                        );
                      })}
                    </Group>
                    <Group gap={4} wrap="nowrap">
                      <ActionIcon variant={item.rating === "up" ? "filled" : "subtle"} color="green" aria-label="Thumbs up"
                                  aria-pressed={item.rating === "up"} disabled={busy(item.id)}
                                  loading={up.isPending && up.variables === item.id}
                                  onClick={() => up.mutate(item.id)}><IconThumbUp size={16} /></ActionIcon>
                      <ActionIcon variant={item.rating === "down" ? "filled" : "subtle"} color="red" aria-label="Thumbs down"
                                  aria-pressed={item.rating === "down"} disabled={busy(item.id)}
                                  loading={down.isPending && down.variables === item.id}
                                  onClick={() => down.mutate(item.id)}><IconThumbDown size={16} /></ActionIcon>
                      <Tooltip label="Explain what should change">
                        <ActionIcon variant={open === item.id ? "filled" : "subtle"} aria-label="Written feedback" aria-expanded={open === item.id}
                                    onClick={() => setOpen(open === item.id ? null : item.id)}><IconPencil size={16} /></ActionIcon>
                      </Tooltip>
                      {item.reply && item.reply_status !== "waiting" && (
                        <Button size="compact-xs" variant="subtle" aria-expanded={shown === item.id}
                                onClick={() => setShown(shown === item.id ? null : item.id)}>
                          {shown === item.id ? "Hide reply" : "Show reply"}
                        </Button>
                      )}
                      {item.email.folder === "spam" && (
                        <Button size="compact-xs" variant="light" leftSection={<IconInbox size={14} />}
                                disabled={item.moved_to_inbox || busy(item.id)} loading={notSpam.isPending && notSpam.variables === item.id}
                                onClick={() => notSpam.mutate(item.id)}>
                          {item.moved_to_inbox ? "In Inbox" : "Not spam"}
                        </Button>
                      )}
                    </Group>
                    {item.comment && <Text size="xs" c="dimmed" lineClamp={2}>“{item.comment}”</Text>}
                  </Table.Td>
                  <Table.Td>
                    {item.applied.map((a, i) => (
                      <Badge key={i} size="xs" variant="outline" mr={4}>
                        {a.memory}{a.label ? `: ${a.label}` : ""}{a.name ? `: ${a.name} v${a.version}` : ""}
                      </Badge>
                    ))}
                  </Table.Td>
                </Table.Tr>
                {item.reply && (item.reply_status === "waiting" || shown === item.id) && (
                  <Table.Tr><Table.Td colSpan={4}><ReplyBox item={item} onDone={refresh} /></Table.Td></Table.Tr>
                )}
                {open === item.id && (
                  <Table.Tr>
                    <Table.Td colSpan={4}><CommentBox item={item} onDone={() => { setOpen(null); refresh(); }} /></Table.Td>
                  </Table.Tr>
                )}
              </Fragment>
            ))}
          </Table.Tbody>
        </Table>
        </Table.ScrollContainer>
      )}
    </Stack>
  );
}
