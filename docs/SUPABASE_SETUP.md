# Supabase memory setup and verification

1. Open the SQL Editor for your Supabase project. For a new project run [001_ronnie.sql](../supabase/migrations/001_ronnie.sql) once. Skip that file if the original Ronnie tables already exist. Run [002_memory_timeline.sql](../supabase/migrations/002_memory_timeline.sql) to add the timeline indexes. This step does not replace existing tables.
2. Create or use a confirmed email and password user in Supabase Authentication. Keep passwords and secret keys out of chat.
3. In Ronnie open **Memory → Settings**. Enable cloud memory. Enter the project URL, publishable key, email and password. Click **Sign in**. The password is used for this session. Confirm the connection in chat. Use **Memory → Refresh** to retry.
4. Start with **Explicit only**. The main switch disables memory. **Suggest for approval** asks before saving recognized statements. **Automatic facts** accepts a narrow group of study and response preferences subject to Memory permissions. Keep local embeddings off unless you already have the optional model.
5. Enable **Use relevant memories in chat** to personalize ordinary chat. Ronnie checks the Memory permission first and requests separate approval before sending retrieved facts to external AI. Declining that second prompt continues the chat without those facts. Memory replies appear privately in chat.

## Manual checks

- Type “Remember that my current project is Cedar.” Repeat it. Expect one entry and an already remembered message. Try “Yaad rakhna mujhe short answers pasand hai” using **Speak**. Read the result in the panel.
- Open **Memory**, search Cedar and press Enter. Pin the entry, select **Pinned**, edit it, archive it and restore it from **Archived**. Use **Delete** and decline the confirmation to verify the record stays available.
- Try “Update my preferred language to Hinglish” and then “Update my preferred language to English”. Verify the replacement preview and the single updated preference.
- With context enabled, ask “What is the name of my current project?” on Ollama and ChatGPT. Approve sharing only the intended test facts. Both should use the saved project. Test a denial as well.
- In an ordinary chat, say “We finished the demo. Still need tests. Next write tests.” Then type “Remember this conversation”. Review the extracted lines before saving. Clear the chat and ask “Where did we leave off?” Verify the saved lines.
- Quit and reopen the Phase 1 build. Sign back in as the same user. Confirm that the data returns. Test a different confirmed user and verify isolation as described below. Remove only your test entries.
- With the network disconnected, check that writes report an unavailable or unconfirmed state. Reconnect, refresh and verify before retrying a write. There is no persistent local memory database.

## Account and data details

Create a hosted project. The migration enables vector in extensions. Embedding use is optional. Create a confirmed email/password user in Authentication. Do not enter a service role or secret key. Settings → Memory accepts only the base https://PROJECTREF.supabase.co URL without trailing slash and a publishable key beginning sb_publishable_. Enable memory, enter email and password, and select Sign in. The password is used once. Reauthenticate after expiration or restart. Sign out drops the local client.

Try remember I prefer short replies, recall short, edit UUID new text, forget UUID, export memory. Export writes plain JSON to the app data folder. Retention applies to new records. Recall returns up to ten results. Enter a topic for keyword filtering. Optional local semantic retrieval requires a local Ollama server with nomic-embed-text producing 768 floats. New embeddings are stored with the account. Cosine scoring runs locally. Disable semantic mode if the model is unavailable. Optional semantic recall ranks the latest 100 active entries. External sharing of recalled facts requires fresh approval.

save chat persists the reviewed recent AI turns. sync settings writes only communication style, speech rate and language. These are one-way snapshots. Sign-in invokes expire_ronnie under the signed-in user. For deletion independent of login, schedule select public.expire_ronnie() in Supabase Cron under the database owner daily. Local export files and backups require separate removal.

[Row level security](https://supabase.com/docs/guides/database/postgres/row-level-security) restricts every table by auth.uid(). Composite foreign keys protect conversation and memory ownership. Validate with two independent users in a test project. Insert as A, verify B cannot read, update, delete or reference A's records. Attempt to insert a mismatched user_id. Test expiration and cascade deletion. Do not test via a service key that bypasses RLS.
