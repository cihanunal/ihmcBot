create table if not exists public.participants (
  id bigint generated always as identity primary key,
  norm_name text not null unique,
  original_name text not null default '',
  title text not null default '',
  email text not null default '',
  phone text not null default '',
  institution text not null default '',
  role text not null default 'Yok',
  payment text not null default 'Ödeme Bekleniyor',
  attendance_type text not null default 'Belirtilmedi',
  intent text not null default 'Hayır',
  days jsonb not null default '{"6":"","7":"","8":""}'::jsonb,
  events text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.submissions (
  id bigint generated always as identity primary key,
  norm_title text not null unique,
  title text not null default '',
  topic text not null default '-',
  boutique text not null default '',
  accepted text not null default 'Evet',
  presenter_norm_name text not null default '',
  payment text not null default 'Hayır',
  presentation_type text not null default '',
  session_time text not null default '',
  hall text not null default '',
  session_id text not null default '',
  source_row integer,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.submission_authors (
  id bigint generated always as identity primary key,
  submission_id bigint not null references public.submissions(id) on delete cascade,
  participant_id bigint references public.participants(id) on delete set null,
  author_order integer not null default 1,
  norm_name text not null default '',
  display_name text not null default '',
  created_at timestamptz not null default now(),
  unique (submission_id, norm_name)
);

create table if not exists public.moderators (
  id bigint generated always as identity primary key,
  name text not null default '',
  institution text not null default '',
  duty text not null default 'Moderator',
  session_time text not null default '',
  hall text not null default '',
  session_id text not null default '',
  online boolean not null default false,
  source_row integer,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.special_events (
  id bigint generated always as identity primary key,
  event_order text not null default '',
  hall text not null default '',
  datetime_text text not null default '',
  main_title text not null default '',
  subtitle text not null default '',
  left_text text not null default '',
  right_text text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists set_participants_updated_at on public.participants;
create trigger set_participants_updated_at
before update on public.participants
for each row execute function public.set_updated_at();

drop trigger if exists set_submissions_updated_at on public.submissions;
create trigger set_submissions_updated_at
before update on public.submissions
for each row execute function public.set_updated_at();

drop trigger if exists set_moderators_updated_at on public.moderators;
create trigger set_moderators_updated_at
before update on public.moderators
for each row execute function public.set_updated_at();

drop trigger if exists set_special_events_updated_at on public.special_events;
create trigger set_special_events_updated_at
before update on public.special_events
for each row execute function public.set_updated_at();

create index if not exists idx_participants_norm_name on public.participants(norm_name);
create index if not exists idx_submissions_norm_title on public.submissions(norm_title);
create index if not exists idx_submissions_program on public.submissions(session_time, hall, session_id, presentation_type);
create index if not exists idx_submission_authors_submission on public.submission_authors(submission_id);
create index if not exists idx_submission_authors_participant on public.submission_authors(participant_id);
create index if not exists idx_moderators_program on public.moderators(session_time, hall, session_id, online);

grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
