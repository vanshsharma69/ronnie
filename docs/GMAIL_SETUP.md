# Gmail

## Easy way: Gmail in Brave (no setup)

Sign in to Gmail in Brave as usual and keep the tab open; it can sit in the background. Then:

- Settings → Gmail → **Alert me about new mail in Brave**. Every 30 seconds Ronnie reads the unread count from the Gmail tab title, “Inbox (3) - you@gmail.com - Gmail”, and alerts you when it rises. The first check sets a baseline. Quiet hours show a silent tray message. Click the alert to bring Gmail forward.
- Say or type **open Gmail** (opens Gmail in Brave, or switches to its tab), **read my emails** or **any new emails** (lists the top five inbox rows, or only unread ones).

Rows are read from the page's accessibility tree, the text a screen reader hears, so the Gmail tab is brought forward while reading. Rows that look like payment or banking mail are hidden. Nothing leaves the laptop unless you then send the text to an online AI. The code is in app/integrations/gmail_web.py. When a Google desktop client JSON is set below, mail commands use the Gmail API instead.

## Advanced: Gmail API (read-only)

1. Create a personal Google Cloud project. Enable Gmail API. In Google Auth Platform fill in branding, support contact and audience. Use External with Testing for a consumer account and add your exact account as a test user. Managed workspaces may require administrator approval.
2. Under Data Access add only [gmail.readonly](https://developers.google.com/workspace/gmail/api/auth/scopes). It is restricted. Create an OAuth client of type Desktop app. Download its original installed-client JSON outside the repository in a private user folder.
3. Enter its full path in Settings → Gmail. Choose Connect Gmail, approve the local permission and complete browser sign-in. The [installed application flow](https://developers.google.com/identity/protocols/oauth2/native-app) uses PKCE and an ephemeral 127.0.0.1 callback. If Windows blocks it or the consent times out, reconnect. Testing refresh tokens can expire in seven days. The refresh token is held in Windows Credential Manager.
4. Use latest email, mail search from:someone@example.com, summarize unread, explain email in Hindi, or read email. Search returns at most five messages. Plain-text body extraction is capped, HTML-only mail falls back to snippets. No links, attachment API calls, sending or mutations. Read email intentionally plays text when speech is enabled.
5. Monitoring defaults off. Enable it and grant Gmail read for this session or Allow low risk. The first eligible timer tick establishes a baseline. Subsequent ticks use [Gmail history](https://developers.google.com/workspace/gmail/api/guides/sync) and deduplicate message IDs in RAM. Quiet hours suppress alerts and still advance the cursor. Restarting establishes a new baseline. Check unread mail for gaps. Importance combines the Gmail label with subject/snippet keywords on up to ten items. No AI cost for polling.
6. Disconnect removes the local token. Disable monitoring and remove access in Google Account → Security → Third-party connections to revoke the grant.

Read the [Workspace data policy](https://developers.google.com/workspace/gmail/api/policy). Keep this a personal deployment. Publication or transfer of restricted data may require verification, disclosures, assessments and additional agreements. Use local processing for private mail. Only approve external processing when permitted.
