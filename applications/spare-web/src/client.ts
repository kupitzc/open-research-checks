import { createClient } from '@supabase/supabase-js';
import type { Config } from './types';
export function connect(c: Config) {
  if (!c.supabaseUrl || !c.publishableKey) return null;
  return createClient(c.supabaseUrl, c.publishableKey, {
    auth: {
      flowType: 'pkce',
      storageKey: 'spare-auth',
      storage: sessionStorage,
      persistSession: true,
      detectSessionInUrl: true,
    },
    global: {
      fetch: (url, init) =>
        fetch(url, { ...init, cache: 'no-store', referrerPolicy: 'no-referrer' }),
    },
  });
}
export type Client = NonNullable<ReturnType<typeof connect>>;
export async function rpc(db: Client | null, name: string, args: Record<string, unknown> = {}) {
  if (!db) throw new Error('This installation has no connected service.');
  const { data, error } = await db.rpc('spare_' + name, args);
  if (error) throw new Error(error.message);
  return data;
}
