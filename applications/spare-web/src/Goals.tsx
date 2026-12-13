import { useState } from 'react';
import { Action, Check, Details, Form, field } from './controls';
import {
  calendarDay,
  cents,
  dayNames,
  money,
  progress,
  shiftDay,
  destination,
  planned,
} from './rules.mjs';
import { label, type Act, type Goal } from './types';
export function GoalForm({ act, done }: { act: Act; done: () => void }) {
  const [kind, setKind] = useState('recovery');
  const today = calendarDay();
  return (
    <section className="card">
      <h2>Create a goal</h2>
      <Form
        onSave={async (d) => {
          const weekdays = d.getAll('days').map(Number);
          if (!weekdays.length) throw Error('Choose at least one scheduled day.');
          await act(
            'create_goal',
            {
              kind,
              starts: field(d, 'start'),
              ends: field(d, 'end'),
              tz: field(d, 'tz'),
              boundary: Number(d.get('boundary')),
              weekdays,
              target: kind === 'fitness' ? Number(d.get('minutes')) : 0,
              self_cents: cents(field(d, 'budget') || '0'),
              reward_label: field(d, 'reward'),
            },
            'Goal created. Your first check-in is ready when you are.',
          );
          done();
        }}
      >
        <label>
          Goal type
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="recovery">Recovery</option>
            <option value="fitness">Fitness</option>
          </select>
        </label>
        {kind === 'fitness' && (
          <label>
            Minutes per scheduled day
            <input type="number" name="minutes" min="0" max="1440" defaultValue="0" required />
            <small>Use 0 for a session goal of any duration.</small>
          </label>
        )}
        <div className="pair">
          <label>
            First day
            <input type="date" name="start" defaultValue={today} required />
          </label>
          <label>
            Last day
            <input type="date" name="end" defaultValue={shiftDay(today, 27)} required />
          </label>
        </div>
        <fieldset className="days">
          <legend>Scheduled days</legend>
          {dayNames.map((n, i) => (
            <label key={n}>
              <input name="days" value={i + 1} defaultChecked type="checkbox" />
              {n}
            </label>
          ))}
        </fieldset>
        <div className="pair">
          <label>
            Time zone
            <input
              name="tz"
              defaultValue={
                Intl.DateTimeFormat().resolvedOptions().timeZone || 'America/Los_Angeles'
              }
              required
            />
          </label>
          <label>
            Day starts at
            <select name="boundary" defaultValue="0">
              {Array.from({ length: 24 }, (_, i) => (
                <option value={i} key={i}>
                  {String(i).padStart(2, '0')}:00
                </option>
              ))}
            </select>
          </label>
        </div>
        <Details title="Add a self-held reward">
          <label>
            Budget you keep (USD)
            <input name="budget" inputMode="decimal" placeholder="0.00" />
          </label>
          <label>
            Personal reward
            <input name="reward" maxLength={70} placeholder="An afternoon at the movies" />
          </label>
          <small>Your money stays with you. You can change or end this plan anytime.</small>
        </Details>
        <button>Create goal</button>
      </Form>
    </section>
  );
}
export function Personal({ g, act }: { g: Goal; act: Act }) {
  const stats = progress(g);
  const last = g.today < g.ends ? g.today : g.ends;
  const [day, setDay] = useState(last < g.starts ? g.starts : last);
  const entry = g.events.find((e) => e.day === day);
  const [correct, setCorrect] = useState(false);
  const isOpen = g.state === 'active' && g.today >= g.starts && g.today <= g.ends;
  const update = (action: string, value: string, cents = 0) =>
    act('goal_update', { gid: g.id, action, value, cents }, 'Goal updated.');
  return (
    <section className="card personal">
      <div className="row">
        <div>
          <span className="eyebrow">Private goal</span>
          <h2>{label(g.kind)} check-in</h2>
        </div>
        <span className="pill">
          {g.state === 'active' && g.today > g.ends ? 'Finished' : label(g.state)}
        </span>
      </div>
      <p>
        {g.starts} – {g.ends} · {g.weekdays.map((i) => dayNames[i - 1]).join(', ')} · {g.tz} ·
        day starts {String(g.boundary).padStart(2, '0')}:00
      </p>
      <div className="metrics">
        <div>
          <strong>{stats.wins}</strong>
          <span>{g.kind === 'recovery' ? 'days met' : 'goals met'}</span>
        </div>
        <div>
          <strong>
            {stats.reported} / {stats.due}
          </strong>
          <span>scheduled days reported</span>
        </div>
        {g.kind === 'fitness' && (
          <div>
            <strong>{stats.minutes}</strong>
            <span>minutes recorded</span>
          </div>
        )}
      </div>
      {g.kind === 'fitness' && (
        <p>
          {g.target ? g.target + ' minutes' : 'One session'} on scheduled days. Other days are
          planned rest.
        </p>
      )}
      {g.starts <= last && (
        <>
          <label>
            Check-in date
            <input
              type="date"
              min={g.starts}
              max={last}
              value={day}
              onChange={(e) => {
                if (e.target.value) setDay(e.target.value);
                setCorrect(false);
              }}
            />
          </label>
          <p>
            <strong>{entry ? label(entry.result) : 'Unknown'}</strong>
            {entry?.result === 'session' ? ' · ' + entry.minutes + ' min' : ''}
            {!planned(day, g.weekdays) ? ' · Unscheduled day' : ''}.{' '}
            {entry ? 'You can correct this report.' : 'A missing report stays unknown.'}
          </p>
          {isOpen || correct ? (
            <Form
              key={day + ':' + (entry?.result ?? 'none') + ':' + entry?.minutes}
              onSave={async (d) => {
                const result = field(d, 'result');
                await act(
                  'event',
                  { gid: g.id, day, result, minutes: Number(d.get('minutes') || 0) },
                  result === 'met' || result === 'session'
                    ? 'Progress recorded. Your earlier achievements count, too.'
                    : result === 'unknown'
                      ? 'Day left unknown.'
                      : 'Check-in saved. Your earlier achievements are still here.',
                );
                setCorrect(false);
              }}
            >
              <label>
                Report
                <select
                  aria-label="Report"
                  name="result"
                  defaultValue={entry?.result ?? (g.kind === 'recovery' ? 'met' : 'session')}
                >
                  {(g.kind === 'recovery'
                    ? ['met', 'slip', 'pause', 'unknown']
                    : ['session', 'rest', 'pause', 'unknown']
                  ).map((r) => (
                    <option key={r} value={r}>
                      {label(r)}
                    </option>
                  ))}
                </select>
              </label>
              {g.kind === 'fitness' && (
                <label>
                  Workout minutes
                  <input
                    type="number"
                    min="0"
                    max="1440"
                    name="minutes"
                    defaultValue={entry?.minutes ?? g.target}
                  />
                </label>
              )}
              <button>Save check-in</button>
            </Form>
          ) : (
            <button className="secondary" onClick={() => setCorrect(true)}>
              Correct a past day
            </button>
          )}
        </>
      )}
      <Details title="Self-held reward">
        <p>
          {g.self_cents ? money(g.self_cents) + ' set aside by you.' : 'No budget set.'}{' '}
          {g.reward_label} {g.self_paused ? 'Plan paused.' : ''}
        </p>
        <Form
          onSave={(d) => update('self', field(d, 'reward'), cents(field(d, 'budget') || '0'))}
        >
          <label>
            Self-held budget (USD)
            <input
              name="budget"
              defaultValue={(g.self_cents / 100).toFixed(2)}
              inputMode="decimal"
            />
          </label>
          <label>
            Personal reward
            <input name="reward" maxLength={70} defaultValue={g.reward_label} />
          </label>
          <button>Save reward plan</button>
        </Form>
        <div className="buttons">
          <Action
            secondary
            onClick={() => update('self_pause', g.self_paused ? 'resume' : 'pause')}
          >
            {g.self_paused ? 'Resume self-held plan' : 'Pause self-held plan'}
          </Action>
          <Action secondary onClick={() => update('self', '', 0)}>
            End self-held plan
          </Action>
        </div>
      </Details>
      <Details title="Payment destination">
        <p>
          Only a confirmed sponsor with an approved reward can see these details. Use a generic
          note when creating a request.
        </p>
        <Form onSave={(d) => update('destination', destination(field(d, 'link')))}>
          <label>
            Recipient link
            <input
              type="url"
              name="link"
              defaultValue={g.destination}
              placeholder="https://paypal.me/YourHandle"
            />
          </label>
          <small>
            Use your PayPal.Me profile, Cash App cashtag or Cash App request link. Clear the
            field to remove it.
          </small>
          <button>Save payment link</button>
        </Form>
        <Form onSave={(d) => update('method', field(d, 'method'))}>
          <label>
            Another way to pay
            <select name="method" defaultValue={g.method}>
              {['Arrange privately', 'Cash', 'Bank transfer', 'Venmo'].map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </label>
          <button className="secondary">Save payment method</button>
        </Form>
      </Details>
      <Details title="Manage goal">
        <div className="buttons">
          {g.state !== 'ended' && (
            <Action
              secondary
              onClick={() => update('state', g.state === 'active' ? 'paused' : 'active')}
            >
              {g.state === 'active' ? 'Pause goal' : 'Resume goal'}
            </Action>
          )}
        </div>
        {g.state !== 'ended' && (
          <Form onSave={() => update('state', 'ended')}>
            <Check name="end">End this goal and cancel future pledge capacity.</Check>
            <button className="secondary">End goal</button>
          </Form>
        )}
        <Form onSave={() => update('delete', 'DELETE')}>
          <Check name="delete">
            Delete this goal, observations and shared reward records for everyone.
          </Check>
          <button className="danger">Delete goal</button>
        </Form>
      </Details>
    </section>
  );
}
