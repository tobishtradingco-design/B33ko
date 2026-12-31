import supabase from './db-client.js';
import { BUILD_ID, cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

const TABLES = ['agents', 'agent_memory', 'tasks', 'queue_jobs', 'schedules', 'catalog_items', 'workflows', 'activity_logs', 'integrations', 'approvals', 'diagnostics', 'app_users', 'app_settings', 'audit_logs'];
const RESTORABLE = ['agents', 'schedules', 'catalog_items', 'workflows', 'integrations', 'app_settings'];

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'backups.read', 'backups');
  try {
    if (req.method === 'GET') {
      const { id, download } = req.query;
      if (id) {
        if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'backups.download', 'backups');
        const br = await supabase.from('backups').select('*').eq('id', id).maybeSingle();
        if (!br.data) return fail(res, 404, 'not_found', 'Backup not found.');
        if (download === '1') {
          res.setHeader('Content-Type', 'application/json');
          res.setHeader('Content-Disposition', 'attachment; filename="b33ko-backup-' + br.data.id + '.json"');
          return res.status(200).send(JSON.stringify({ backup: { id: br.data.id, name: br.data.name, created_at: br.data.created_at, build: BUILD_ID }, tables: br.data.tables, row_counts: br.data.row_counts, snapshot: br.data.snapshot }));
        }
        const { snapshot, ...meta } = br.data;
        return ok(res, { ...meta, snapshot_bytes: JSON.stringify(snapshot || {}).length });
      }
      const { data, error } = await supabase.from('backups').select('id,name,status,tables,row_counts,created_by,created_at').order('id', { ascending: false });
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'backups.write', 'backups');
    const body = readBody(req);
    if (req.method === 'POST' && (body.action || 'create') === 'create') {
      const name = v.str(body.name || ('backup-' + new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')), 160) || 'backup';
      const snapshot = {};
      const row_counts = {};
      for (const t of TABLES) {
        const r = await supabase.from(t).select('*').limit(5000);
        if (r.error) throw new Error('backup read failed on ' + t + ': ' + r.error.message);
        snapshot[t] = r.data || [];
        row_counts[t] = (r.data || []).length;
      }
      const { data, error } = await supabase.from('backups').insert({ name, status: 'complete', tables: TABLES, row_counts, snapshot, created_by: ctx.email }).select('id,name,status,tables,row_counts,created_by,created_at').single();
      if (error) throw error;
      await audit(ctx.email, 'backups.create', 'backups:' + data.id, true, { name, row_counts });
      await activity(ctx.email, 'backup.created', 'backup', data.id, { name });
      return ok(res, data, 201);
    }
    if (req.method === 'POST' && body.action === 'restore') {
      if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'backups.restore', 'backups');
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const br = await supabase.from('backups').select('*').eq('id', id).maybeSingle();
      if (!br.data) return fail(res, 404, 'not_found', 'Backup not found.');
      const snap = br.data.snapshot || {};
      const report = {};
      for (const t of RESTORABLE) {
        const rows = Array.isArray(snap[t]) ? snap[t] : [];
        const clean = rows.map((r) => { const { id: _i, created_at: _c, updated_at: _u, ...rest } = r; return rest; });
        await supabase.from(t).delete().neq('id', -1);
        if (clean.length) {
          const ins = await supabase.from(t).insert(clean);
          if (ins.error) { report[t] = 'FAILED: ' + ins.error.message; continue; }
        }
        report[t] = 'restored ' + clean.length + ' rows';
      }
      await audit(ctx.email, 'backups.restore', 'backups:' + id, true, { report });
      await activity(ctx.email, 'backup.restored', 'backup', id, { report });
      return ok(res, { ok: true, report, note: 'Only non-referential tables restored: ' + RESTORABLE.join(', ') + '. Tasks/jobs/approvals/logs intentionally untouched.' });
    }
    if (req.method === 'DELETE') {
      if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'backups.delete', 'backups');
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const { error } = await supabase.from('backups').delete().eq('id', id);
      if (error) throw error;
      await audit(ctx.email, 'backups.delete', 'backups:' + id, true, {});
      return ok(res, { ok: true });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('backups error:', err); return fail(res, 500, 'backups_failed', err.message); }
}
