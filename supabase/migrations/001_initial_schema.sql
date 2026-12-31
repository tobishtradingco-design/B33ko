-- LEGACY (2026-12-31): not the schema the API uses. Apply migrations/001_init.sql instead.
-- It lacks app_settings, queue_jobs, app_users, audit_logs and other tables api/ reads.
-- Kept for history; tests/schema-coverage.test.mjs checks the real schema.
-- B33KO Database Schema Migration
-- Run in Supabase SQL Editor

-- Enable UUID extension
create extension if not exists "uuid-ossp";

-- Agents table
create table agents (
  id uuid primary key default uuid_generate_v4(),
  name text not null,
  status text default 'idle',
  model text,
  config jsonb,
  created_at timestamp default now(),
  updated_at timestamp default now()
);

-- Tasks table
create table tasks (
  id uuid primary key default uuid_generate_v4(),
  title text not null,
  description text,
  prompt text,
  status text default 'pending',
  priority integer default 0,
  agent_id uuid references agents(id),
  parent_task_id uuid references tasks(id),
  result jsonb,
  error text,
  retries integer default 0,
  max_retries integer default 3,
  created_at timestamp default now(),
  started_at timestamp,
  completed_at timestamp,
  cancelled_at timestamp
);

-- Memories table
create table memories (
  id uuid primary key default uuid_generate_v4(),
  key text not null unique,
  value jsonb,
  category text,
  tags text[],
  ttl timestamp,
  created_at timestamp default now(),
  updated_at timestamp default now()
);

-- Conversations table
create table conversations (
  id uuid primary key default uuid_generate_v4(),
  title text,
  metadata jsonb,
  created_at timestamp default now(),
  updated_at timestamp default now()
);

-- Messages table
create table messages (
  id uuid primary key default uuid_generate_v4(),
  conversation_id uuid references conversations(id),
  role text,
  content text,
  metadata jsonb,
  created_at timestamp default now()
);

-- Telegram messages table
create table telegram_messages (
  id bigint primary key,
  chat_id bigint,
  from_user jsonb,
  text text,
  entities jsonb,
  date integer,
  message_id integer,
  created_at timestamp default now()
);

-- Approvals table
create table approvals (
  id uuid primary key default uuid_generate_v4(),
  task_id uuid references tasks(id),
  status text default 'pending',
  approver_id text,
  decision text,
  comments text,
  created_at timestamp default now(),
  responded_at timestamp
);

-- Schedules table
create table schedules (
  id uuid primary key default uuid_generate_v4(),
  name text not null,
  cron_expression text,
  command text,
  status text default 'active',
  last_run timestamp,
  next_run timestamp,
  created_at timestamp default now()
);

-- Insert default B33KO data
insert into agents (name, status, model, config) values
  ('b33ko-core', 'idle', 'gpt-4', '{"temperature": 0.7, "max_tokens": 4000}'),
  ('b33ko-research', 'idle', 'gpt-4', '{"temperature": 0.3, "max_tokens": 8000}'),
  ('b33ko-code', 'idle', 'gpt-4', '{"temperature": 0.2, "max_tokens': 16000}'),
  ('b33ko-design', 'idle', 'gpt-4', '{"temperature": 0.8, "max_tokens": 4000}')
on conflict do nothing;

-- Create indexes for performance
create index idx_tasks_status_agent on tasks(status, agent_id);
create index idx_tasks_parent on tasks(parent_task_id);
create index idx_messages_conversation on messages(conversation_id);
create index idx_memories_key on memories(key);
create index idx_memories_category on memories(category);
create index idx_telegram_chat on telegram_messages(chat_id);
create index idx_schedules_next_run on schedules(next_run) where status = 'active';