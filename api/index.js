// Single Vercel Function that serves every /api/<route> path.
// Vercel Hobby allows at most 12 functions per deployment; B33KO has 21 handlers, so they live
// in api/_routes/ (underscore folders are not deployed as functions) and this file dispatches.
// vercel.json rewrites /api/:route* to /api?__route=:route*. URLs seen by the app do not change.

import activity from './_routes/activity.js';
import agent from './_routes/agent.js';
import agentMemory from './_routes/agent-memory.js';
import agents from './_routes/agents.js';
import approvals from './_routes/approvals.js';
import audit from './_routes/audit.js';
import backups from './_routes/backups.js';
import catalog from './_routes/catalog.js';
import diagnostics from './_routes/diagnostics.js';
import health from './_routes/health.js';
import integrations from './_routes/integrations.js';
import knowledge from './_routes/knowledge.js';
import providers from './_routes/providers.js';
import queue from './_routes/queue.js';
import schedules from './_routes/schedules.js';
import settings from './_routes/settings.js';
import status from './_routes/status.js';
import tasks from './_routes/tasks.js';
import telegram from './_routes/telegram.js';
import users from './_routes/users.js';
import worker from './_routes/worker.js';
import workflows from './_routes/workflows.js';

export const ROUTES = {
  'activity': activity,
  'agent': agent,
  'agent-memory': agentMemory,
  'agents': agents,
  'approvals': approvals,
  'audit': audit,
  'backups': backups,
  'catalog': catalog,
  'diagnostics': diagnostics,
  'health': health,
  'integrations': integrations,
  'knowledge': knowledge,
  'providers': providers,
  'queue': queue,
  'schedules': schedules,
  'settings': settings,
  'status': status,
  'tasks': tasks,
  'telegram': telegram,
  'users': users,
  'worker': worker,
  'workflows': workflows,
};

export function routeName(req) {
  const q = req.query || {};
  let r = q.__route;
  if (Array.isArray(r)) r = r.join('/');
  if (!r) {
    const path = String(req.url || '').split('?')[0];
    r = path.replace(/^\/api\/?/, '');
  }
  return String(r || '').split('/')[0];
}

export default async function handler(req, res) {
  const name = routeName(req);
  if (req.query) delete req.query.__route;
  const h = Object.prototype.hasOwnProperty.call(ROUTES, name) ? ROUTES[name] : null;
  if (!h) return res.status(404).json({ error: 'not_found', route: name });
  return h(req, res);
}
