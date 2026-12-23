// One handled email: what came in, what the agent did, its reply, and the feedback that teaches it.

import { ActionIcon, Alert, Anchor, Avatar, Badge, Button, Group, Paper, Stack, Text, Textarea, Timeline, Title, Tooltip } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import {
  IconAlertTriangle, IconBrain, IconCalendar, IconExternalLink, IconFilter, IconInbox, IconSend, IconThumbDown, IconThumbUp, IconTool, IconTrash,
} from "@tabler/icons-react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api";
import { COLOR, currentLabel, DECISION, LABELS, meetingTime, REPLY, sender, steps, type Item } from "./items";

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
    <Paper withBorder p="md" style={{ borderColor: item.reply_status === "waiting" ? "var(--mantine-color-yellow-5)" : undefined }}>
      <Stack gap="sm">
        <Group justify="space-between" gap="xs">
          <Text size="sm" fw={600}>{item.reply_status === "sent" ? "Reply" : "Suggested reply"}</Text>
          {item.reply_status && REPLY[item.reply_status] && (
            <Badge variant="light" color={REPLY[item.reply_status].color}>{REPLY[item.reply_status].text}</Badge>
          )}
        </Group>
        <Text size="xs" c="dimmed">To {item.reply.to} · {item.reply.subject}</Text>
        <Text size="sm" style={{ whiteSpace: "pre-wrap" }}>{item.reply.content}</Text>
        {item.meeting && (
          <Text size="sm" c={item.event_id ? "teal" : undefined}>
            <IconCalendar size={14} style={{ verticalAlign: "middle" }} /> {item.meeting.subject}, {meetingTime(item.meeting)}
            {item.event_id ? ": booked" : item.reply_status === "waiting" ? ": booked when you send" : ": not booked"}
          </Text>
        )}
        {item.reply_status === "waiting" && (
          <Group gap="xs">
            <Button size="sm" color="teal" leftSection={<IconSend size={14} />} disabled={decide.isPending}
                    loading={decide.isPending && decide.variables === "send"} onClick={() => decide.mutate("send")}>Send</Button>
            <Button size="sm" variant="default" leftSection={<IconTrash size={14} />} disabled={decide.isPending}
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
    <Stack gap="xs">
        <Textarea size="sm" aria-label="Written feedback" placeholder="What should the assistant do differently? (rewrites its instructions)" autosize minRows={2}
                  value={comment} onChange={(e) => setComment(e.currentTarget.value)} />
        <Group>
          <Button size="xs" variant="light" disabled={!comment.trim()} loading={rate.isPending} onClick={() => rate.mutate()}>Apply feedback</Button>
        </Group>
        {rate.error && <Alert color="red">{rate.error.message}</Alert>}
    </Stack>
  );
}


function Teach({ item, onDone }: { item: Item; onDone: () => void }) {
  type Vote = { rating: "up" | "down" | "label" | "not_spam"; label?: string };
  const vote = useMutation({
    mutationFn: (v: Vote) => api.post<{ summary: string }>(`/feedback/${item.id}`, v),
    onSuccess: (r) => { notifications.show({ color: "teal", message: r.summary }); onDone(); },
    onError: (e) => notifications.show({ color: "red", title: "Feedback not saved", message: e.message }),
  });
  const now = vote.isPending ? vote.variables : null;
  return (
    <Paper withBorder p="md">
      <Stack gap="sm">
        <Text size="sm" fw={600}><IconBrain size={16} style={{ verticalAlign: "text-bottom" }} /> Teach it</Text>
        <Group gap="xs">
          <Text size="sm" c="dimmed">Right decision:</Text>
          {LABELS.map((l) => (
            <Button key={l} size="compact-sm" color={COLOR[l]} variant={currentLabel(item) === l ? "filled" : "default"}
                    aria-pressed={currentLabel(item) === l} disabled={vote.isPending} loading={now?.label === l}
                    onClick={() => vote.mutate({ rating: "label", label: l })}>{l}</Button>
          ))}
          <Tooltip label="Good: remember this decision for similar emails">
            <ActionIcon variant={item.rating === "up" ? "filled" : "default"} color="teal" aria-label="Thumbs up" aria-pressed={item.rating === "up"}
                        disabled={vote.isPending} loading={now?.rating === "up"} onClick={() => vote.mutate({ rating: "up" })}><IconThumbUp size={16} /></ActionIcon>
          </Tooltip>
          <Tooltip label="Not good: say what was wrong below">
            <ActionIcon variant={item.rating === "down" ? "filled" : "default"} color="red" aria-label="Thumbs down" aria-pressed={item.rating === "down"}
                        disabled={vote.isPending} loading={now?.rating === "down"} onClick={() => vote.mutate({ rating: "down" })}><IconThumbDown size={16} /></ActionIcon>
          </Tooltip>
          {item.email.folder === "spam" && (
            <Button size="compact-sm" variant="light" leftSection={<IconInbox size={14} />} disabled={item.moved_to_inbox || vote.isPending}
                    loading={now?.rating === "not_spam"} onClick={() => vote.mutate({ rating: "not_spam" })}>
              {item.moved_to_inbox ? "In your Inbox" : "Not spam"}
            </Button>
          )}
        </Group>
        <CommentBox item={item} onDone={onDone} />
        {item.applied.length > 0 && (
          <Group gap={6}>
            <Text size="xs" c="dimmed">Learned from this email:</Text>
            {item.applied.map((a, i) => (
              <Badge key={i} size="sm" variant="light" color="grape" tt="none">
                {a.memory}{a.label ? `: ${a.label}` : ""}{a.name ? `: ${a.name} v${a.version}` : ""}
              </Badge>
            ))}
          </Group>
        )}
      </Stack>
    </Paper>
  );
}

export function EmailDetail({ item, onDone }: { item: Item; onDone: () => void }) {
  const viz = useQuery({ queryKey: ["viz-config"], queryFn: () => api.get<{ enabled: boolean; direct_url: string; pages: Record<string, string> }>("/visualizations/config") });
  const from = sender(item.email.author);
  const warnings = item.notification?.warnings ?? [];
  const trace = viz.data?.enabled && item.trace_id ? `${viz.data.direct_url}${viz.data.pages.traces}/${item.trace_id}` : null;
  return (
    <Stack gap="md">
      <Group justify="space-between" align="flex-start" wrap="nowrap">
        <Group wrap="nowrap" align="flex-start">
          <Avatar name={from.name} color="initials" radius="xl" />
          <div>
            <Title order={3} fz="lg">{item.email.subject}</Title>
            <Text size="sm" c="dimmed">{from.name} · {from.address} · {new Date(item.created_at).toLocaleString()}</Text>
          </div>
        </Group>
        {trace && <Anchor href={trace} target="_blank" rel="noreferrer" size="sm" style={{ whiteSpace: "nowrap" }}>Trace <IconExternalLink size={13} /></Anchor>}
      </Group>
      {item.email.folder === "spam" && <Alert color="orange" p="xs">Found in your Spam folder: reported at most, never answered.</Alert>}
      <Paper p="md" bg="var(--mantine-color-default-hover)">
        <Text size="sm" style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{item.email.email_thread.trim()}</Text>
      </Paper>
      <Timeline bulletSize={24} lineWidth={2} active={99} color="gray">
        <Timeline.Item color={COLOR[item.classification]} bullet={<IconFilter size={13} />} title={<Text size="sm" fw={600}>{DECISION[item.classification]}</Text>}>
          <Text size="sm" c="dimmed">{item.reasoning}</Text>
        </Timeline.Item>
        {steps(item).map((s, i) => (
          <Timeline.Item key={i} color="indigo" bullet={<IconTool size={13} />} title={<Text size="sm" fw={600}>{s.title}</Text>}>
            <Text size="sm" c="dimmed" lineClamp={3}>{s.result}</Text>
          </Timeline.Item>
        ))}
        {item.notification?.escalation && (
          <Timeline.Item color="orange" bullet={<IconAlertTriangle size={13} />} title={<Text size="sm" fw={600}>Left the decision to you</Text>}>
            <Text size="sm" c="dimmed">{item.notification.escalation}</Text>
          </Timeline.Item>
        )}
        {warnings.map((w) => (
          <Timeline.Item key={w} color="orange" bullet={<IconAlertTriangle size={13} />} title={<Text size="sm" fw={600}>Check this</Text>}>
            <Text size="sm" c="dimmed">{w}</Text>
          </Timeline.Item>
        ))}
      </Timeline>
      <ReplyBox item={item} onDone={onDone} />
      <Teach key={item.id} item={item} onDone={onDone} />
    </Stack>
  );
}
