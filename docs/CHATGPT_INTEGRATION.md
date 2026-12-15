# ChatGPT via Codex

Ronnie uses the [official Codex App Server](https://developers.openai.com/codex/app-server/) over a local standard input/output connection. This is a Codex client using [ChatGPT authentication](https://developers.openai.com/codex/auth/). The active ChatGPT account's Codex limits and workspace rules apply. ChatGPT web chat history is separate.

1. Keep the official OpenAI Codex extension installed in VS Code. Ronnie locates its Windows x64 executable.
2. Open Settings → Intelligence → ChatGPT via Codex. If VS Code already has a ChatGPT login, use Send to Codex immediately. Select Sign in with ChatGPT to display the active account and plan in the conversation. If needed, complete the official browser flow. No login secrets belong in Ronnie or .env.
3. Use another ChatGPT account starts the official login flow after a warning. Signing in can also change the shared VS Code account. Check the plan again after signing in. Account billing and plan changes must be handled in ChatGPT.
4. Each submitted chat includes up to eight recent conversational messages. New chat clears that context. Explain screen and message summaries request additional permission. Cancel stops local processing and closes the server. Requests already transmitted can count against usage.

Ronnie requests ephemeral, read-only Codex threads with shell, apps, plugins, hooks and web search disabled. It refuses API-key sessions, unexpected approval requests and connected MCP servers. It does not read Codex token files. Codex manages its own account and service data under its terms. Keep the VS Code extension up to date. App Server features can change.

## Models and speed

Settings → Intelligence lists the models your account offers (read from Codex with `model/list`; **Refresh model list** re-reads it). Pick a **Chat model** for questions and voice chat and a **Live & tasks model** for live mode, commands and agent planning. Defaults: GPT-6.2 Sol for chat, GPT-6.1 Terra (built for screens and computer use) for live and tasks. **Fast mode** requests the priority service tier (1.5–2× faster; on some models it uses more of your plan's limits, shown under the model pickers). **Thinking** sets reasoning effort; low is fastest.

Ronnie keeps one Codex App Server running in the background and shares it between chat, commands, agent planning and live mode, so the ~3 s cost of starting Codex and reading the account is paid once, not per request. It starts when Ronnie starts (with ChatGPT selected) and again the moment you start talking, closes after 15 idle minutes, and reconnects automatically if Codex exits. Stop and Esc interrupt the running turn (`turn/interrupt`). Live-mode screenshots are 1280 px JPEGs; the spoken answer starts as soon as its first sentence has streamed in.

## Optional other providers

[Eligible subscribers may claim API credits](https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions). Availability and quota are account specific. Check the API organization and limits before enabling requests. Use the [API quickstart](https://developers.openai.com/api/docs/quickstart) to create a project key and save it in Settings → Intelligence. Choose OpenAI explicitly. Every request requires approval and may incur charges. HTTP 429 ends the request without retry.

[GPT-4.1 mini](https://developers.openai.com/api/docs/models/gpt-4.1-mini) documents image input, streaming and function calling. The adapter uses Chat Completions, limits direct API images to this profile, and does not grant model functions direct control. No live key was supplied. For Ollama, run a local-only server on 127.0.0.1:11434 with cloud disabled and type the installed model tag. Check model licensing. Model capabilities vary. No Ollama installation was found on PATH. Offline mode provides deterministic local commands only.
