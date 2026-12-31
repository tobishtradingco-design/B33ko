import { createClient } from '@supabase/supabase-js';

let supabase = null;
let credentialsMissing = false;

const url = process.env.SUPABASE_URL || process.env.VITE_SUPABASE_URL;
const key = process.env.SUPABASE_SERVICE_ROLE_KEY || process.env.VITE_SUPABASE_ANON_KEY;

if (!url || !key) {
  credentialsMissing = true;
} else {
  supabase = createClient(url, key, {
    auth: {
      persistSession: false,
      autoRefreshToken: false,
    },
    global: {
      fetch: async (fetchUrl, options) => {
        const res = await fetch(fetchUrl, options);
        if (!res.ok && res.status >= 500) {
          console.error('[supabase] Connection error:', res.status);
        }
        return res;
      },
    },
    db: {
      schema: 'public',
    },
  });
}

// Export a client that throws 503 if credentials missing
const createProxyClient = () => {
  return new Proxy({}, {
    get(target, prop) {
      if (credentialsMissing) {
        const err = new Error('Supabase credentials not configured');
        err.status = 503;
        err.code = 'DATABASE_CONFIG_MISSING';
        throw err;
      }
      if (!supabase) {
        const err = new Error('Supabase client not initialized');
        err.status = 503;
        throw err;
      }
      return supabase[prop];
    }
  });
};

export default createProxyClient();