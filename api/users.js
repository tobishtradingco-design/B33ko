import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, readBody, v, isAdminKey } from './_lib.js';

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;

  // Fail closed - require authentication
  const authHeader = req.headers.authorization;

  let userId = null;
  let userEmail = null;
  let userRole = null;
  let userRow = null;

  // Admin automation key (ADMIN_API_KEY, constant-time). Never the service-role key.
  if (isAdminKey(req)) {
    userId = 'admin-api-key';
    userEmail = 'admin-api-key@b33ko.dev';
    userRole = 'admin';
  } else if (authHeader && authHeader.startsWith('Bearer ')) {
    // JWT auth - verify with Supabase
    const token = authHeader.slice(7);
    try {
      const { data: { user }, error } = await supabase.auth.getUser(token);
      if (error || !user) {
        return fail(res, 401, 'unauthenticated', 'Invalid or expired token');
      }
      userId = user.id;
      userEmail = user.email;

      // Get user role from app_users table
      const { data: appUser, error: appError } = await supabase
        .from('app_users')
        .select('role')
        .eq('auth_id', userId)
        .single();

      if (appError && appError.code !== 'PGRST116') {
        console.error('App user lookup error:', appError);
      }

      userRole = appUser?.role || 'viewer';
      userRow = appUser;
    } catch (e) {
      console.error('JWT verification failed:', e);
      return fail(res, 401, 'unauthenticated', 'Token verification failed');
    }
  } else {
    // No auth - deny access (fail closed)
    return fail(res, 401, 'unauthenticated', 'Authentication required');
  }

  const body = readBody(req);

  // GET /me
  if (req.method === 'GET' && req.query?.me === '1') {
    if (!userRole) {
      return fail(res, 401, 'unauthenticated', 'Authentication required');
    }
    return ok(res, { registered: true, email: userEmail, role: userRole, user: userRow });
  }

  // POST /users - only admin
  if (req.method === 'POST') {
    const action = body.action || 'create';
    if (action === 'register') {
      // Registration for new users - requires JWT with email
      if (!userEmail) {
        return fail(res, 400, 'validation', 'Email required for registration');
      }
      // Check if already registered
      const { data: existing, error: existingErr } = await supabase
        .from('app_users')
        .select('id,role')
        .eq('auth_id', userId)
        .maybeSingle();

      if (existingErr) console.error('User lookup error:', existingErr);
      if (existing) {
        const role = existing.role || 'viewer';
        return ok(res, { registered: true, role });
      }

      // Create new user
      const displayName = v.str(body.display_name || userEmail.split('@')[0], 120) || 'user';
      const { data, error } = await supabase
        .from('app_users')
        .insert({
          auth_id: userId,
          email: userEmail,
          display_name: displayName,
          role: 'viewer',
          active: true
        })
        .select()
        .single();

      if (error) {
        console.error('User creation error:', error);
        return fail(res, 500, 'database_error', 'Failed to create user');
      }

      return ok(res, { registered: true, role: 'viewer', user: data }, 201);
    }
  }

  // Other methods require admin
  if (userRole !== 'admin') {
    return fail(res, 403, 'forbidden', 'Admin access required');
  }

  return fail(res, 404, 'not_found', 'Endpoint not implemented');
}