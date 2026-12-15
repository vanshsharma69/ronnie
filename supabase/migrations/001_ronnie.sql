begin;
create extension if not exists vector with schema extensions;
set local search_path = public, extensions;
do $$
declare t text;
begin
  foreach t in array array['profiles','companion_settings','conversations','messages',
    'memories','memory_embeddings','email_metadata','notifications','permissions',
    'action_approvals','automation_logs','device_settings']
  loop
    execute format('create table public.%I (
        id uuid primary key default gen_random_uuid(),
        user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
        created_at timestamptz not null default now(),
        expires_at timestamptz default now()+interval ''90 days'',
        payload jsonb not null default ''{}''::jsonb,
        unique(user_id,id))',t);
    execute format('alter table public.%I enable row level security',t);
    execute format('revoke all on public.%I from public, anon, authenticated',t);
    execute format('grant select, insert, update, delete on public.%I to authenticated',t);
    execute format('create policy own_rows on public.%I for all to authenticated
      using ((select auth.uid())=user_id) with check ((select auth.uid())=user_id)',t);
    execute format('create index on public.%I(user_id,created_at desc)',t);
    execute format('create index on public.%I(expires_at)',t);
  end loop;
end $$;
alter table public.profiles add unique(user_id);
alter table public.companion_settings add unique(user_id);
alter table public.messages add column conversation_id uuid not null,
  add foreign key(user_id,conversation_id) references public.conversations(user_id,id) on delete cascade;
alter table public.memory_embeddings add column memory_id uuid not null,
  add column embedding vector(768) not null,
  add unique(user_id,memory_id),
  add foreign key(user_id,memory_id) references public.memories(user_id,id) on delete cascade;
create function public.expire_ronnie() returns void language plpgsql security invoker set search_path='' as $$
declare t text;
begin
 foreach t in array array['profiles','companion_settings','conversations','messages','memories',
   'memory_embeddings','email_metadata','notifications','permissions','action_approvals',
   'automation_logs','device_settings']
 loop
   execute format('delete from public.%I where expires_at<=now()',t);
 end loop;
end $$;
revoke all on function public.expire_ronnie() from public,anon;
grant execute on function public.expire_ronnie() to authenticated;
commit;
