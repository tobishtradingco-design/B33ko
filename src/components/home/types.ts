export interface StatusData {
  build: string;
  time: string;
  counts: Record<string, number>;
  integrations: { name: string; provider: string; mode: string; last_check_at: string | null; last_result: string | null }[];
  recentActivity: { id: number; actor: string; action: string; entity_type: string; entity_id: string | null; created_at: string }[];
  diagnostics: { check_name: string; status: string; checked_at: string }[];
}

export interface PendingApproval {
  id: number;
  title: string;
  action_type: string;
  payload: Record<string, unknown>;
  requested_by: string;
  status: string;
  created_at: string;
}

export interface ScheduleRow {
  id: number;
  name: string;
  interval_minutes: number;
  enabled: boolean;
  last_run_at: string | null;
  next_run_at: string;
}

export interface MemoryFact {
  id: number;
  agent_id?: number;
  fact: string;
  created_at: string;
}
