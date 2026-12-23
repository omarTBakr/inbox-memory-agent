// Every email the assistant handled: a list on the left, the chosen email with its reply and feedback on the right.
// Sending and rating here have the same effect as the Telegram buttons.

import { Alert, Avatar, Badge, Button, Center, Grid, Group, Loader, Paper, SegmentedControl, Stack, Text, Title, UnstyledButton } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { IconInbox, IconSend } from "@tabler/icons-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { EmailDetail } from "./inbox/EmailDetail";
import { COLOR, currentLabel, REPLY, sender, type Item } from "./inbox/items";

const FILTERS: Record<string, { text: string; match: (i: Item) => boolean }> = {
  all: { text: "All", match: () => true },
  waiting: { text: "Waiting for you", match: (i) => i.reply_status === "waiting" },
  respond: { text: "Respond", match: (i) => currentLabel(i) === "respond" },
  notify: { text: "Notify", match: (i) => currentLabel(i) === "notify" },
  ignore: { text: "Ignored", match: (i) => currentLabel(i) === "ignore" },
};

function when(date: string) {
  const d = new Date(date);
  return d.toDateString() === new Date().toDateString()
    ? d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })
    : d.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

function Row({ item, active, onClick }: { item: Item; active: boolean; onClick: () => void }) {
  const from = sender(item.email.author);
  const status = item.reply_status === "waiting" || item.reply_status === "failed" || item.reply_status === "unknown" || item.reply_status === "sent"
    ? REPLY[item.reply_status] : null;
  return (
    <UnstyledButton onClick={onClick} aria-current={active} p="sm" w="100%"
                    style={{ borderRadius: "var(--mantine-radius-md)", background: active ? "var(--mantine-primary-color-light)" : undefined }}>
      <Group wrap="nowrap" align="flex-start" gap="sm">
        <Avatar name={from.name} color="initials" radius="xl" size="md" />
        <div style={{ minWidth: 0, flex: 1 }}>
          <Group justify="space-between" wrap="nowrap" gap="xs">
            <Text size="sm" fw={600} truncate>{from.name}</Text>
            <Text size="xs" c="dimmed" style={{ whiteSpace: "nowrap" }}>{when(item.created_at)}</Text>
          </Group>
          <Text size="sm" truncate>{item.email.subject}</Text>
          <Group gap={6} mt={4}>
            <Badge size="xs" variant="light" color={COLOR[currentLabel(item)]}>{currentLabel(item)}</Badge>
            {item.email.folder === "spam" && <Badge size="xs" variant="outline" color="orange">{item.moved_to_inbox ? "was spam" : "spam"}</Badge>}
            {status && <Badge size="xs" variant="dot" color={status.color}>{status.text}</Badge>}
          </Group>
        </div>
      </Group>
    </UnstyledButton>
  );
}

export function InboxPage() {
  const queryClient = useQueryClient();
  const items = useQuery({ queryKey: ["feedback"], queryFn: () => api.get<Item[]>("/feedback?limit=100"), refetchInterval: 15000 });
  const listener = useQuery({ queryKey: ["listener"], queryFn: () => api.get<{ running: boolean; last_error: string | null }>("/feedback/listener"), refetchInterval: 15000 });
  const [filter, setFilter] = useState("all");
  const [params, setParams] = useSearchParams();
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["feedback"] });
  const digest = useMutation({
    mutationFn: () => api.post<{ items: number; messages_sent: number }>("/feedback/digest/send"),
    onSuccess: (r) => notifications.show({ message: r.items ? `${r.items} ignored email(s), ${r.messages_sent} message(s) sent` : "No ignored emails waiting" }),
    onError: (e) => notifications.show({ color: "red", title: "Digest not sent", message: e.message }),
  });
  const all = items.data ?? [];
  const shown = all.filter(FILTERS[filter].match);
  const chosen = all.find((i) => i.id === params.get("email")) ?? shown[0];

  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Inbox</Title>
        <Group>
          <Badge color={listener.data?.running ? "teal" : "gray"} variant="dot">Telegram {listener.data?.running ? "connected" : "off"}</Badge>
          <Button size="xs" variant="default" leftSection={<IconSend size={14} />} loading={digest.isPending} onClick={() => digest.mutate()}>
            Send digest of ignored emails
          </Button>
        </Group>
      </Group>
      {listener.data?.last_error && <Alert color="yellow">Telegram: {listener.data.last_error}</Alert>}
      {items.isLoading && <Loader />}
      {items.error && (
        <Alert color="red" title="Could not load handled emails">
          {items.error.message}
          <Group mt="sm"><Button size="xs" variant="light" loading={items.isFetching} onClick={() => items.refetch()}>Retry</Button></Group>
        </Alert>
      )}
      {items.data && all.length === 0 && (
        <Paper withBorder p="xl">
          <Stack align="center" gap="xs">
            <IconInbox size={40} stroke={1.3} />
            <Text fw={600}>No emails handled yet</Text>
            <Text size="sm" c="dimmed" ta="center">Turn on the watcher to handle new mail as it arrives, or try the sample emails first.</Text>
            <Group mt="xs">
              <Button component={Link} to="/setup/gmail">Connect Gmail</Button>
              <Button component={Link} to="/setup/review" variant="default">Try the samples</Button>
            </Group>
          </Stack>
        </Paper>
      )}
      {all.length > 0 && (
        <>
          <SegmentedControl value={filter} onChange={(f) => { setFilter(f); setParams({}, { replace: true }); }} size="sm" w="fit-content" maw="100%" style={{ overflowX: "auto" }}
                            data={Object.entries(FILTERS).map(([value, f]) => ({ value, label: `${f.text} ${all.filter(f.match).length}` }))} />
          <Grid gap="md">
            <Grid.Col span={{ base: 12, md: 4 }}>
              <Paper withBorder p={6} mah={{ base: 320, md: "calc(100vh - 200px)" }} style={{ overflowY: "auto" }}>
                {shown.map((i) => <Row key={i.id} item={i} active={i.id === chosen?.id} onClick={() => setParams({ email: i.id }, { replace: true })} />)}
                {shown.length === 0 && <Center p="lg"><Text size="sm" c="dimmed">Nothing here</Text></Center>}
              </Paper>
            </Grid.Col>
            <Grid.Col span={{ base: 12, md: 8 }}>
              {chosen && <Paper withBorder p="lg"><EmailDetail key={chosen.id} item={chosen} onDone={refresh} /></Paper>}
            </Grid.Col>
          </Grid>
        </>
      )}
    </Stack>
  );
}
