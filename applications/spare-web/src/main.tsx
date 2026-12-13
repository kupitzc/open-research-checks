import { useCallback, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import type { Session } from '@supabase/supabase-js';
import { connect, rpc, type Client } from './client';
import { Action, Check, Form, field } from './controls';
import { GoalForm, Personal } from './Goals';
import { Sponsorship } from './Sponsorship';
import { Information, Support } from './Information';
import { errText, label, type Act, type Config, type Home } from './types';
import './style.css';

function Landing({ db, name, invited }: { db: Client | null; name: string; invited: boolean }) {
  return (
    <main className="landing">
      <div className="hero">
        <div className="hero-text">
          <span className="eyebrow">
            {invited ? 'Private invitation' : 'Personal goals · Private support'}
          </span>
          <h1>
            {invited ? 'Someone invited you to help.' : 'Make progress at your own pace.'}
          </h1>
          <p>
            {invited
              ? 'Sign in to request a role. The participant reviews your identity before sharing anything.'
              : 'Set a recovery or fitness goal, keep track of the days you show up, and invite someone you trust to support a milestone.'}
          </p>
          {db ? (
            <Action
              onClick={async () => {
                const { error } = await db.auth.signInWithOAuth({
                  provider: 'google',
                  options: {
                    redirectTo: location.origin + '/',
                    scopes: 'openid email profile',
                  },
                });
                if (error) throw error;
              }}
            >
              Continue with Google
            </Action>
          ) : (
            <p className="setup">Private build · Sign-in opens when hosting is connected.</p>
          )}
          <small>Free for adults in Nevada and California.</small>
        </div>
        <div
          className="hero-art"
          aria-label="A rising path connecting three milestones"
          role="img"
        >
          <div className="sun" />
          <div className="contour c1" />
          <div className="contour c2" />
          <div className="contour c3" />
          <div className="art-track">
            <i />
            <i />
            <i />
          </div>
        </div>
      </div>
      <div className="intro">
        <article>
          <span className="motif">◷</span>
          <h2>Check in privately</h2>
          <p>
            Log a workout or a recovery day. A missed report stays unknown, and a setback leaves
            earlier achievements intact.
          </p>
        </article>
        <article>
          <span className="motif">◎</span>
          <h2>Choose your support</h2>
          <p>
            Keep a personal reward, or agree on milestones and amounts with one sponsor. You
            choose who can see what.
          </p>
        </article>
        <article>
          <span className="motif">↗</span>
          <h2>Pay directly</h2>
          <p>
            The sponsor pays the participant through their own provider or in person. {name}{' '}
            records each person’s acknowledgement.
          </p>
        </article>
      </div>
    </main>
  );
}
function Workspace({
  db,
  session,
  token,
  clear,
}: {
  db: Client;
  session: Session;
  token: string;
  clear: () => void;
}) {
  const [home, setHome] = useState<Home | null>(null),
    [error, setError] = useState(''),
    [notice, setNotice] = useState(''),
    [creating, setCreating] = useState(false),
    [tab, setTab] = useState('goals'),
    [chosen, setChosen] = useState('');
  const ver = useRef(0);
  const refresh = useCallback(async () => {
    const seq = ++ver.current;
    const data = await rpc(db, 'home');
    if (seq === ver.current) {
      setHome(data);
      setError('');
    }
  }, [db]);
  useEffect(() => {
    const safe = () => {
      if (navigator.onLine && document.visibilityState === 'visible')
        void refresh().catch((e) => setError(errText(e)));
    };
    safe();
    const timer = setInterval(safe, 15000);
    window.addEventListener('focus', safe);
    window.addEventListener('online', safe);
    return () => {
      ++ver.current;
      clearInterval(timer);
      window.removeEventListener('focus', safe);
      window.removeEventListener('online', safe);
    };
  }, [refresh]);
  const act: Act = async (name, args, message) => {
    if (!navigator.onLine) throw Error('Reconnect before saving.');
    const r = await rpc(db, name, args);
    await refresh();
    setNotice(message);
    return r;
  };
  const g = home?.goals.find((g) => g.id === chosen) ?? home?.goals[0];
  const p = home?.plans.find((p) => p.gid === g?.id);
  async function signOut() {
    const { error } = await db.auth.signOut({ scope: 'local' });
    if (error) throw error;
    clear();
    location.replace('/');
  }
  async function exportData() {
    const latest = await rpc(db, 'export');
    const url = URL.createObjectURL(
      new Blob(
        [
          JSON.stringify(
            {
              exported_at: new Date().toISOString(),
              account_email: session.user.email,
              ...latest,
            },
            null,
            2,
          ),
        ],
        { type: 'application/json' },
      ),
    );
    const a = document.createElement('a');
    a.href = url;
    a.download = 'spare-private-export.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <main className="workspace">
      <div className="topline">
        <span className="eyebrow">Your workspace</span>
        <Action secondary onClick={signOut}>
          Sign out
        </Action>
      </div>
      {error && (
        <p className="alert" role="alert">
          {error}{' '}
          <button
            className="secondary"
            onClick={() => void refresh().catch((e) => setError(errText(e)))}
          >
            Try again
          </button>
        </p>
      )}
      {!home ? (
        <p>Loading your records…</p>
      ) : !home.member ? (
        <section className="card narrow">
          <h1>Join the beta</h1>
          <p>{session.user.email}</p>
          <Form
            onSave={(d) =>
              act(
                'enroll',
                {
                  region: field(d, 'region'),
                  acknowledged: d.has('adult') && d.has('consent'),
                },
                'Your workspace is ready.',
              )
            }
          >
            <label>
              Where do you live?
              <select name="region" required defaultValue="">
                <option value="" disabled>
                  Select your state
                </option>
                <option value="NV">Nevada</option>
                <option value="CA">California</option>
              </select>
            </label>
            <Check name="adult">
              I am at least 18, live in this state and accept the{' '}
              <a href="/terms" target="_blank" rel="noreferrer">
                terms
              </a>
              .
            </Check>
            <Check name="consent">
              I agree to optional collection and use of my goal reports, schedule, rewards and
              decisions to run this service. I can withdraw by deleting my account.{' '}
              <a href="/privacy" target="_blank" rel="noreferrer">
                Consumer health data policy
              </a>
            </Check>
            <button>Join beta</button>
          </Form>
          <AccountDeletion db={db} clear={clear} />
        </section>
      ) : (
        <>
          <h1>
            {tab === 'account' ? 'Account' : tab === 'shared' ? 'Shared with you' : 'My goals'}
          </h1>
          <nav className="tabs" aria-label="Workspace">
            {[
              ['goals', 'My goals'],
              ['shared', 'Shared with me'],
              ['account', 'Account'],
            ].map(([id, name]) => (
              <button
                key={id}
                aria-pressed={tab === id}
                onClick={() => {
                  setTab(id);
                  setNotice('');
                }}
              >
                {name}
              </button>
            ))}
          </nav>
          {notice && (
            <p className="flash" role="status">
              {notice}
            </p>
          )}
          {token && (
            <section className="card">
              <h2>Request invitation access</h2>
              <p>
                The participant will see {session.user.email} to confirm who you are. No goal
                information is shared until they confirm.
              </p>
              <Form
                onSave={async () => {
                  await act(
                    'claim',
                    { token },
                    'Request sent. The participant needs to confirm your identity.',
                  );
                  clear();
                  setTab('shared');
                }}
              >
                <Check name="claim">
                  Share my account email with the person who invited me.
                </Check>
                <button>Request access</button>
              </Form>
              <button className="secondary" onClick={clear}>
                Dismiss invitation
              </button>
            </section>
          )}
          {tab === 'goals' && (
            <>
              {!creating && (
                <div className="toolbar">
                  {home.goals.length > 0 && (
                    <label>
                      Selected goal
                      <select value={g?.id} onChange={(e) => setChosen(e.target.value)}>
                        {home.goals.map((x) => (
                          <option value={x.id} key={x.id}>
                            {label(x.kind)} · {x.starts} · {x.id.slice(0, 6)}
                          </option>
                        ))}
                      </select>
                    </label>
                  )}
                  <button onClick={() => setCreating(true)}>New goal</button>
                </div>
              )}
              {creating ? (
                <>
                  <button className="textbtn" onClick={() => setCreating(false)}>
                    Back to goals
                  </button>
                  <GoalForm
                    act={async (n, a, m) => {
                      const id = await act(n, a, m);
                      setChosen(String(id));
                      return id;
                    }}
                    done={() => setCreating(false)}
                  />
                </>
              ) : g && p ? (
                <div className="columns">
                  <Personal key={g.id} g={g} act={act} />
                  <Sponsorship key={p.gid} p={p} g={g} act={act} />
                </div>
              ) : (
                <div className="empty">
                  <h2>Your first goal starts here.</h2>
                  <p>
                    Choose recovery or fitness, a schedule, and an end date. Add a sponsor
                    anytime.
                  </p>
                </div>
              )}
            </>
          )}
          {tab === 'shared' && (
            <>
              <div className="toolbar">
                <p>Your confirmed sponsor and verifier roles.</p>
                <Action
                  secondary
                  onClick={async () => {
                    await refresh();
                    setNotice('Shared agreements refreshed.');
                  }}
                >
                  Refresh agreements
                </Action>
              </div>
              {home.plans
                .filter((p) => p.role !== 'participant')
                .map((p) => (
                  <Sponsorship p={p} act={act} key={p.gid} />
                ))}
              {!home.plans.some((p) => p.role !== 'participant') && (
                <div className="empty">
                  <h2>No shared agreements yet</h2>
                  <p>
                    Open a private invitation and request access. The participant confirms your
                    identity.
                  </p>
                </div>
              )}
            </>
          )}
          {tab === 'account' && (
            <section className="card narrow">
              <h2>Your records</h2>
              <p>
                {session.user.email} · {home.member.region}
              </p>
              <p>
                Your export includes personal goals, reports, accepted relationships and
                available reward history. Keep downloaded files private.
              </p>
              <Action onClick={exportData}>Export my data</Action>
              {home.notices.map((n, i) => (
                <p key={i}>
                  Deletion notice · {new Date(n.at).toLocaleDateString()} · A participant
                  deleted shared goal {n.goal_id}. Delete any exported copies of this goal.
                </p>
              ))}
              <AccountDeletion db={db} clear={clear} />
            </section>
          )}
        </>
      )}
    </main>
  );
}
function AccountDeletion({ db, clear }: { db: Client; clear: () => void }) {
  return (
    <details>
      <summary>Delete account and withdraw collection consent</summary>
      <div className="inside">
        <Form
          onSave={async (d) => {
            await rpc(db, 'delete_account', { confirmation: field(d, 'confirm') });
            clear();
            await db.auth.signOut({ scope: 'local' }).catch(() => {});
            sessionStorage.removeItem('spare-auth');
            location.replace('/');
          }}
        >
          <p>
            This deletes your identity, personal goals and their shared records. Download your
            export first.
          </p>
          <label>
            Type DELETE to confirm
            <input name="confirm" autoComplete="off" required pattern="DELETE" />
          </label>
          <button className="danger">Delete account</button>
        </Form>
      </div>
    </details>
  );
}
function App({ config, db }: { config: Config; db: Client | null }) {
  const [session, setSession] = useState<Session | null>(null),
    [ready, setReady] = useState(!db),
    [online, setOnline] = useState(navigator.onLine);
  const [token, setToken] = useState(sessionStorage.getItem('spare-invitation') ?? '');
  const [authError, setAuthError] = useState('');
  useEffect(() => {
    const capture = () => setToken(captureInvitation());
    window.addEventListener('hashchange', capture);
    return () => window.removeEventListener('hashchange', capture);
  }, []);
  const clear = () => {
    sessionStorage.removeItem('spare-invitation');
    setToken('');
  };
  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener('online', update);
    window.addEventListener('offline', update);
    return () => {
      window.removeEventListener('online', update);
      window.removeEventListener('offline', update);
    };
  }, []);
  useEffect(() => {
    if (!db) return;
    let live = true;
    const { data } = db.auth.onAuthStateChange((_event, s) => {
      if (live) {
        setSession(s);
        setReady(true);
      }
    });
    db.auth.getSession().then(({ error }) => {
      if (live && error) {
        setAuthError(error.message);
        setReady(true);
      }
    });
    return () => {
      live = false;
      data.subscription.unsubscribe();
    };
  }, [db]);
  const path = location.pathname.replace(/\/$/, '') || '/';
  return (
    <>
      <header>
        <div className="bar">
          <a className="brand" href="/">
            <img src="/icon.svg" alt="" />
            {config.name}
          </a>
          <a href="/support">Support</a>
        </div>
      </header>
      {!online && (
        <div role="status" className="offline">
          You are offline. Reconnect to load or save private records.
        </div>
      )}
      {authError && (
        <p className="alert" role="alert">
          {authError}
        </p>
      )}
      {path === '/support' ? (
        <Support key={session?.user.id ?? 'anonymous'} db={db} signedIn={!!session} />
      ) : path === '/privacy' || path === '/terms' ? (
        <Information page={path} config={config} />
      ) : path !== '/' ? (
        <main className="reading">
          <h1>Page unavailable</h1>
          <a href="/">Return to goals</a>
        </main>
      ) : !ready ? (
        <main className="reading">Checking sign-in…</main>
      ) : session && db ? (
        <Workspace
          key={session.user.id}
          db={db}
          session={session}
          token={token}
          clear={clear}
        />
      ) : (
        <Landing db={db} name={config.name} invited={!!token} />
      )}
      <footer>
        <span>{config.name}</span>
        <nav>
          <a href="/privacy">Consumer health data privacy</a>
          <a href="/terms">Terms</a>
          <a href="/support">Contact</a>
        </nav>
      </footer>
    </>
  );
}
function captureInvitation() {
  const invite = location.hash.match(/^#invite=([a-f0-9]{64})$/);
  if (invite) {
    sessionStorage.setItem('spare-invitation', invite[1]);
    history.replaceState(null, '', location.pathname);
  }
  return sessionStorage.getItem('spare-invitation') ?? '';
}
async function start() {
  captureInvitation();
  const config: Config = await fetch('/config.json', { cache: 'no-store' }).then((r) => {
    if (!r.ok) throw Error();
    return r.json();
  });
  document.title = config.name;
  createRoot(document.getElementById('root')!).render(
    <App config={config} db={connect(config)} />,
  );
}
start().catch(() => {
  document.getElementById('root')!.textContent =
    'Unable to load SPARE. Check your connection and reload.';
});
