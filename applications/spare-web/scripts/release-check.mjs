import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
const dir = resolve(process.argv[2] ?? 'dist');
const c = JSON.parse(await readFile(resolve(dir, 'config.json'), 'utf8'));
const fail = (m) => {
  console.error(m);
  process.exitCode = 1;
};
if (!/^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(c.supabaseUrl))
  fail('Set the HTTPS URL of the selected Supabase project in config.json.');
if (!/^sb_publishable_[a-zA-Z0-9_-]+$/.test(c.publishableKey))
  fail('Use the public sb_publishable_ key from that project.');
if (!c.name?.trim() || !c.operator?.trim())
  fail('Set the selected display and operator names.');
const headers = await readFile(resolve(dir, '_headers'), 'utf8');
if (
  !headers.includes('Referrer-Policy: no-referrer') ||
  !headers.includes('Cache-Control: no-store')
)
  fail('Missing privacy response headers.');
if (!process.exitCode)
  console.log(
    'Static configuration checks passed. Hosted OAuth, permissions and operator support still require live verification.',
  );
