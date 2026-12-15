-- Add indexes to Ronnie's existing owner-scoped JSONB records.
-- No policy changes, data rewrites, or changes to retention.
begin;
create unique index if not exists ronnie_active_slot
on public.memories (user_id, (payload->>'slot'))
where payload->>'slot' is not null and (payload->>'archived') is distinct from 'true';
create index if not exists ronnie_category_time
on public.memories (user_id,(payload->>'category'),created_at desc,id);
create index if not exists ronnie_pinned_time
on public.memories (user_id,created_at desc,id) where payload->>'pinned'='true';
commit;
