# Runtime architecture

```mermaid
flowchart TD
  Mic[Toggled microphone] --> Whisper[Local VAD and Whisper]
  Whisper --> Review[Editable input]
  Review --> Router[Local command dispatcher]
  Router --> Gate[Local gate and transaction prompt]
  Gate --> UIA[Windows UIA and restricted input]
  Gate --> Gmail[Gmail read only]
  Gate --> Cloud[Supabase Auth and REST]
  Gate --> Model[ChatGPT via Codex, API or Ollama]
  UIA --> Analysis[Isolated analysis with tools disabled]
  Gmail --> Analysis
  Analysis --> Gate
  Model --> Proposal[Validated suggestion]
  Proposal --> Review
  Model --> Output[Panel and optional SAPI playback]
  Output --> Pet[Qt state and timer]
```

app/main.py owns Qt objects and worker lifecycle. A request has its own stop event, configuration snapshot and history copy. Qt's pool runs synchronous integrations and an asyncio loop for streamed model traffic. Queued signals carry text and permission requests back to the UI. The handler discards cancelled and stale generations. Stop clears grants and invalidates pending work. A 120-second watchdog bounds UI waiting. Library calls may complete later. Dispatch never evaluates model-generated code.

app/agent.py routes explicit text. app/tools.py defines structured proposals. A regular conversation retains up to eight messages in process memory. Sensitive local results use a separate result type. Email, pasted chat and screen analysis omit history and tool definitions. Supabase is contacted for explicit memory operations only. Neither remote approvals nor model messages enter the permission manager as authorization.

The overlay, settings file and permission gate work without accounts. No local database or listening service is needed. Google browser sign-in briefly binds loopback for its OAuth callback.
