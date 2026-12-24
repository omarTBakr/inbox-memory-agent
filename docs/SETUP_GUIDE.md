# Setup guide

<!-- Generated from config/guides.yml by `make docs`; edit that file instead. -->

The setup wizard (http://localhost:5173/setup) walks through these steps in order. Each step saves on its own, so you can come back later; Settings shows the same forms afterwards.

## 1. System

### Start the services

1. Start the containers with `make up` (Postgres, Langfuse, MLflow).
2. Make sure Ollama is running on this machine if you use local models (`ollama serve`, usually already running).
3. Press **Check again**; every row should be green.
4. First time only, press **Initialise database** to create the tables.

> A red row shows the error; `make logs S=<service>` shows that container's logs.  

## 2. Profile

### Tell the assistant who you are

1. Fill in every field marked with a red `*`; fields still showing `TODO` are flagged.
2. Pick your time zone and working days; meeting length and buffer drive the calendar suggestions.
3. Write triage rules in plain language (what to ignore, what to tell you about, what to answer).
4. List the topics the assistant must never decide for you under **Escalate when** (approvals, money, legal...); it sends a holding reply and flags those emails.
5. Press **Save**.

> Triage rules and agent instructions are only the starting point; feedback (`make teach`) refines them later.  

## 3. Notifications

### 1 · Create your bot and copy its token

1. Watch every click in the [setup video](https://omartbakr.github.io/demos/inbox-memory-agent-setup.mp4#t=98) (Telegram starts at 1:38), or follow the steps below.
2. Open [@BotFather](https://t.me/BotFather) in Telegram, press **Start** and send `/newbot`. Already have a bot? Send `/mybots`, choose it and press **API Token**.
3. Send a name, for example `Inbox Agent`, then a username that ends in `bot`.
4. BotFather answers with the token, which looks like `123456789:AA...`. Copy all of it.

> The token is a password for your bot. If you ever shared it, send `/revoke` to BotFather and use the new one.  

### 2 · Say hello to your bot

1. Open your own bot, not BotFather, with the `t.me/...` link in BotFather's reply.
2. Press **Start**, then send any message, for example `hello`. The bot doesn't answer yet; that is normal.

> A bot can only write to people who wrote to it first.  

### 3 · Connect it here

1. **Channels**: click the box and choose `telegram`. A field **Telegram bot token** appears; paste the token. If it is already saved, leave it.
2. At the bottom press **Detect Telegram chat id**. A list **Chats that messaged your bot** appears; choose your name and **Telegram chat id** fills in.
3. Switch **Dry run** off. While it is on, nothing is really sent.
4. Leave **Telegram api id**, **api hash** and **phone** empty, and press **Save**.
5. Press **Test telegram**. A message from your bot arrives on your phone.

> **No chats yet?** Send your bot another message and press **Detect** again; Telegram keeps messages for the app for 24 hours.  

### Telegram Saved Messages (optional private log, no phone alert)

1. Go to [my.telegram.org](https://my.telegram.org), log in with your phone, open **API development tools** and create an app (any name).
2. Here, choose channel `telegram_self` and fill in **api_id**, **api_hash** and your phone with `+`.
3. Press **Send login code**; Telegram sends a code to your Telegram app.
4. Enter the code (and your two-step verification password if you use one) and press **Log in**.
5. Press **Save**, then **Test telegram (self)**; the message appears in Saved Messages.

> This login gives the app access to your Telegram account; it is stored encrypted. Log out here to remove it.  

## 4. Gmail

### 1 · Create a Google Cloud project and enable the two APIs

1. Watch every click in the [setup video](https://omartbakr.github.io/demos/inbox-memory-agent-setup.mp4) (2 minutes), or follow the steps below.
2. Open [New project](https://console.cloud.google.com/projectcreate) and sign in with the Gmail account the assistant will use. It is free and needs no card.
3. **Project name**: type `inbox-agent`. Leave the rest and press **Create**; it takes a few seconds.
4. Look at the project name at the top left of the page. If it isn't `inbox-agent`, click it and choose `inbox-agent`. Check this again whenever a page looks empty.
5. {'Open [Gmail API](https://console.cloud.google.com/apis/library/gmail.googleapis.com) and press the blue **Enable** button. It worked when a page opens that says **Status': 'Enabled**.'}
6. Open [Google Calendar API](https://console.cloud.google.com/apis/library/calendar-json.googleapis.com) and press **Enable** too (only needed for meetings).

### 2 · Tell Google about your app and allow your address

1. Open [Google Auth Platform](https://console.cloud.google.com/auth/overview) and press **Get started**. If there is no such button, it is already done; go to step 6.
2. **App information**: app name `Inbox Agent`, support email = your address. Press **Next**.
3. **Audience**: choose **External**. Press **Next**.
4. **Contact information**: your address again. Press **Next**.
5. Tick the box to agree to the policy, press **Continue**, then **Create**.
6. Open [Audience](https://console.cloud.google.com/auth/audience). Under **Test users** press **Add users**, type the Gmail address the assistant will read, and press **Save**. Without this, Google refuses the connection.

> Leave the app in "Testing"; don't press **Publish app**. Google then asks you to reconnect every 7 days.  

### 3 · Create the client and download the JSON file

1. Open [Clients](https://console.cloud.google.com/auth/clients) and press **Create client** at the top.
2. **Application type**: choose **Web application**. The name can be anything, for example `inbox-agent-web`. If you see **Use this client for an AI-powered agent**, leave it unticked.
3. Leave **Authorized JavaScript origins** empty.
4. Under **Authorized redirect URIs** (the second list) press **Add URI** and paste exactly `http://localhost:8000/api/gmail/oauth/callback`, with no space or `/` at the end.
5. Press **Create**. A window opens with the client ID and the client secret.
6. In that window press **Download JSON**, before you close it. The file goes to your Downloads folder and its name starts with `client_secret_`.

> **Closed the window too early?** Google shows the full secret only once. Open the client in the list, press **Add secret** and download the new one, or delete the client and repeat this section.  
> This file is a password for your app. Don't send it to anyone and don't put it in a public folder.  
> **Desktop app** clients work too, but only from the terminal with `make gmail-auth`.  

### 4 · Upload the file and connect your account

1. Back on this page, press **Upload client JSON** and choose the `client_secret_….json` file from Downloads. The grey label changes to "client saved".
2. Press **Connect Google** and choose the same Gmail address you added as a test user.
3. Google warns "Google hasn't verified this app". This is your own app: press **Continue**, or **Advanced → Go to Inbox Agent**.
4. Tick **all** the boxes (Gmail and Calendar) and press **Continue**. You return here with "Google account connected".
5. Press **Test connection**; it shows your address and unread count.
6. Choose the **Approval mode** and press **Save**. With `approve`, nothing is sent before you tap **Send**.

### 5 · Handle new mail automatically

1. Under **Watch for new mail**, switch on **Handle new emails automatically**.
2. Send yourself a test email; within the check interval (`Poll seconds`) it appears in the list with its decision, and a Telegram message arrives if notifications are on.
3. Press **Check now** to check immediately instead of waiting.

> Only emails that arrive after you switch it on are handled. After a restart it continues where it stopped, without a second draft.  
> It runs while the app runs. `make worker` runs the same watcher without the UI; only one of them works at a time.  
> Replies are saved as Gmail drafts in the same conversation. **Approval mode** decides the rest: `approve` (sent when you tap **Send** in Telegram or on the Inbox page), `draft_only` (you send it from Gmail) or `auto_send` (sent directly unless a check raised a warning).  
> Mailing lists, no-reply addresses and automatic emails are never answered.  
> Handled emails get the label in `Processed label`; leave it empty for none.  

### 6 · Include the Spam folder (optional)

1. Turn on **Include spam** in the form above and press **Save**; `Spam query` chooses which Spam emails are checked (default unread).
2. A Spam email the assistant thinks is genuine arrives on Telegram marked "⚠️ From your Spam folder"; ignored ones appear in the digest marked "(spam)".
3. If it is genuine, tap **📥 Not spam**; the email moves to your Inbox and similar emails will be reported next time.

> Spam emails are never answered, whatever the triage decides; Spam is often phishing.  
> **📥 Not spam** moves the email only when you tap it.  

### Troubleshooting

1. **Watcher shows "Another watcher is handling this mailbox"**: `make worker` or a second copy of the app is running; stop one.
2. **Error 400: redirect_uri_mismatch**: your client is a Desktop app, or the Web client lacks the exact redirect URI. Add it to a Web client, or use `make gmail-auth` with the Desktop client.
3. **Error 403: access_denied** / "has not completed the Google verification process": you chose an account that isn't a test user. Choose the right one, or add it under **Audience → Test users**. A change can take from 5 minutes to a few hours.
4. **Test connection fails with "Gmail API has not been used in project"**: enable the Gmail API (section 1) and retry after a minute.
5. **invalid_grant / token expired**: press **Reconnect Google** (test-mode tokens expire after 7 days).

## 5. Calendar

### Use Google Calendar (optional)

1. Enable the [Google Calendar API](https://console.cloud.google.com/apis/library/calendar-json.googleapis.com) in the same Google Cloud project.
2. Turn **Enabled** on here and press **Save**.
3. Go back to the Gmail step and press **Reconnect Google** so the calendar permission is granted.

> The app reads only when you are busy, never the titles or guests of your events.  
> A meeting is booked, and the other person invited, only when you approve the reply that suggests it.  
> Without the calendar, the assistant never offers a time; it tells the sender you will answer personally.  

## 6. Model

### Local model (Ollama)

1. Install [Ollama](https://ollama.com/download) and pull a model with tool calling, e.g. `ollama pull gemma4:e4b`.
2. Choose provider **Local (Ollama)**; installed models are listed automatically with their capabilities.
3. Pick a model, press **Test this model**; both checks must pass. Then press **Save**.

> If the structured-output check fails, try another model or switch **Reasoning** on/off.  

### API model

1. Create an API key: [Anthropic](https://console.anthropic.com/settings/keys), [OpenAI](https://platform.openai.com/api-keys) or [Google AI Studio](https://aistudio.google.com/apikey); for an OpenAI-compatible server use its URL and key.
2. Choose the provider, paste the key into **Api key**, press **Load available models** and pick one.
3. Press **Test this model**, then **Save**.

> Email content is sent to the provider when an API model is used.  

## 7. Embeddings

### Choose the embedding model

1. Local: `ollama pull nomic-embed-text`, choose provider **Local (Ollama)** and the model.
2. Press **Test embeddings**; if the dimensions differ, press **Use N dimensions**. Then **Save**.

> Memories are stored with these vectors; changing model or dimensions later means existing memories must be re-indexed.  

## 8. Review

### Try it out

1. Press **Dry run on sample emails**; triage accuracy should be close to 100%.
2. With Gmail connected, press **Run on my latest Gmail emails** (read-only; nothing is marked read or sent).
3. Check Telegram for the summaries if notifications are on.

> Runs are tracked in [MLflow](http://localhost:5000) and traced in [Langfuse](http://localhost:3000); `docs/LANGFUSE.md` lists the metrics to watch.  

### Watch how it's doing

1. Open **Tracing** in the side menu for the headline numbers (feedback, triage mix, cost, latency, tokens, warnings).
2. Below them, the full Langfuse UI is embedded; log in once with the Langfuse account from `.env` if it asks.
3. `docs/LANGFUSE.md` explains every number and what to do when one drifts.

### Give feedback (teaches the assistant)

1. Under each Telegram notification: `ignore · notify · respond` with ✓ on the current decision, then 👍 · 👎 · ✍️ feedback. The daily digest has one such row per ignored email.
2. Tap another label to correct the decision (similar emails will follow it); tap the ticked label or 👍 to confirm it.
3. ✍️ feedback: reply to the bot with what should change; it rewrites the assistant's instructions.
4. The **Feedback** page shows every handled email, its rating and which memory each feedback changed; you can rate there too.

> Feedback is only accepted from your configured chat id.  
> Set the digest time and turn it on/off in Notifications; **Send digest of ignored emails** on the Inbox page sends it immediately.
