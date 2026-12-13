import { useState } from 'react';
import { Action, Check, Copy, Details, Form, field } from './controls';
import { money, cents, paymentUrl, achieved, planned } from './rules.mjs';
import { label, statusText, type Act, type Goal, type Plan, type Milestone } from './types';
function Invitations({ p, act }: { p: Plan; act: Act }) {
  const [links, setLinks] = useState<Record<string, string>>({});
  return (
    <>
      {['sponsor', 'verifier'].map((role) => {
        const person = role === 'sponsor' ? p.sponsor : p.verifier;
        const i = p.invites.find((i) => i.role === role);
        const invite = (action: string, share_kind = false) =>
          act(
            'invite',
            { gid: p.gid, role_name: role, action, share_kind, expected: i?.claimant ?? null },
            action === 'confirm'
              ? 'Sharing confirmed.'
              : action === 'issue'
                ? 'Invitation ready.'
                : 'Invitation revoked.',
          );
        return (
          <div className="subcard" key={role}>
            <h4>{role === 'verifier' ? 'Optional verifier' : 'Sponsor'}</h4>
            {person ? (
              <p>{person}</p>
            ) : i?.claimant ? (
              <Form
                onSave={async (d) => {
                  await invite('confirm', d.has('kind'));
                  setLinks({ ...links, [role]: '' });
                }}
              >
                <strong>{i.email}</strong>
                <p>
                  {role === 'sponsor'
                    ? 'This person will see your account email, pledge terms, submitted milestone dates, decisions and reasons, and approved payment details.'
                    : 'This person will see pledge terms, submitted milestone dates, decisions and reasons. They may decide milestones when you both select verifier approval.'}{' '}
                  Your check-ins stay private.
                </p>
                <label className="check">
                  <input type="checkbox" name="kind" />
                  Also share the goal type
                </label>
                <Check name="consent">I recognize this person and agree to this sharing.</Check>
                <button>Confirm {role}</button>
              </Form>
            ) : (
              <>
                <p>
                  {i
                    ? 'This single-use invitation expires ' +
                      new Date(i.expires).toLocaleString() +
                      '.'
                    : 'Invite someone you know. You review their identity before sharing.'}
                </p>
                {i && links[role] && (
                  <Copy value={links[role]} label={label(role) + ' invitation link'} />
                )}
                <Action
                  secondary
                  onClick={async () => {
                    const token = await invite('issue');
                    setLinks({ ...links, [role]: location.origin + '/#invite=' + token });
                  }}
                >
                  {i ? 'Replace' : 'Create'} {role} invitation
                </Action>
              </>
            )}
            {i && (
              <Action
                secondary
                onClick={async () => {
                  await invite('revoke');
                  setLinks({ ...links, [role]: '' });
                }}
              >
                Revoke {role} invitation
              </Action>
            )}
          </div>
        );
      })}
    </>
  );
}
function Reward({ p, m, act }: { p: Plan; m: Milestone; act: Act }) {
  const [review, setReview] = useState(false);
  const ack = (outcome: string) =>
    act('ack', { mid: m.id, outcome }, statusText(outcome) + '.');
  return (
    <article className="milestone">
      <div className="row">
        <h4>{m.day ?? 'Retained reward'}</h4>
        <strong>{money(m.amount)}</strong>
      </div>
      <p className="status">
        {p.role === 'verifier' && m.state === 'approved' ? 'Approved' : statusText(m.state)}
      </p>
      {p.role === 'participant' && m.state === 'clarify' && (
        <p>
          Review your check-in, clarify privately with the approver, then resubmit this day.
        </p>
      )}
      {m.decisions.length > 0 && (
        <ul>
          {m.decisions.map((d, i) => (
            <li key={i}>
              {label(d.by_role)} ·{' '}
              {d.outcome === 'approved' ? 'Approved' : statusText(d.outcome)}
              {d.reason ? ' · ' + d.reason : ''}
            </li>
          ))}
        </ul>
      )}
      {p.role === p.approver &&
        p.state === 'pledged' &&
        m.state === 'submitted' &&
        !p.revoked && (
          <Form
            onSave={(d) =>
              act(
                'decide',
                { mid: m.id, outcome: field(d, 'outcome'), reason: field(d, 'reason') },
                'Decision recorded.',
              )
            }
          >
            <label>
              Decision
              <select name="outcome">
                <option value="approved">Approve</option>
                <option value="declined">Decline</option>
                <option value="clarify">Needs clarification</option>
              </select>
            </label>
            <label>
              Optional shared reason
              <input
                name="reason"
                maxLength={140}
                placeholder="Keep private health details out"
              />
            </label>
            <button>Record decision</button>
          </Form>
        )}
      {p.role === 'sponsor' && m.state === 'approved' && (
        <>
          <button className="secondary" onClick={() => setReview(!review)}>
            {review ? 'Close payment review' : 'Pay directly'}
          </button>
          {review && (
            <div className="review">
              <h4>Review direct payment</h4>
              <p>
                <strong>{money(m.amount)} USD</strong> to{' '}
                {p.recipient ?? 'the original participant'}
              </p>
              {p.destination && (
                <>
                  <p className="wrap">{paymentUrl(p.destination, m.amount)}</p>
                  <a
                    className="button"
                    target="_blank"
                    rel="noopener noreferrer"
                    referrerPolicy="no-referrer"
                    href={paymentUrl(p.destination, m.amount)}
                  >
                    Open{' '}
                    {p.destination.startsWith('https://paypal.me/') ? 'PayPal' : 'Cash App'}
                  </a>
                </>
              )}
              <p>
                Paid another way? {p.method ?? 'Arrange privately'}. Check the recipient and
                amount in the provider. Complete payment there or pay another way. Returning
                here leaves this record awaiting payment.
              </p>
              <Form onSave={() => ack('sent')}>
                <Check name="sent">I already sent {money(m.amount)} to the participant.</Check>
                <button>Mark sent</button>
              </Form>
            </div>
          )}
        </>
      )}
      {p.role === 'participant' && (m.state === 'sent' || m.state === 'disputed') && (
        <div className="buttons">
          <Action onClick={() => ack('received')}>Confirm received</Action>
          {m.state === 'sent' && (
            <Action secondary onClick={() => ack('disputed')}>
              Not received / dispute
            </Action>
          )}
        </div>
      )}
    </article>
  );
}
export function Sponsorship({ p, g, act }: { p: Plan; g?: Goal; act: Act }) {
  const own = p.role === 'participant';
  const eligible =
    g?.events.filter(
      (e) =>
        achieved(g, e) &&
        planned(e.day, g.weekdays) &&
        (!p.milestones.some((m) => m.day === e.day) ||
          p.milestones.some((m) => m.day === e.day && m.state === 'clarify')),
    ) ?? [];
  const terms = (
    action: string,
    cap_cents: number | null,
    unit_cents: number | null,
    approval: string | null,
  ) =>
    act(
      'terms',
      { gid: p.gid, action, cap_cents, unit_cents, approval },
      action === 'cancel'
        ? 'Future pledge capacity canceled.'
        : action === 'accept'
          ? 'Pledge accepted.'
          : 'Terms sent for review.',
    );
  return (
    <section className="card">
      <div className="row">
        <div>
          <span className="eyebrow">{own ? 'Private support' : label(p.role) + ' view'}</span>
          <h2>
            {own ? 'Sponsorship' : p.kind ? label(p.kind) + ' agreement' : 'Shared agreement'}
          </h2>
        </div>
        <span className="pill">{statusText(p.state)}</span>
      </div>
      {!own && p.recipient && <p>Participant · {p.recipient}</p>}
      {own && !p.revoked && p.state !== 'canceled' && (
        <Details title="People and invitations">
          <Invitations p={p} act={act} />
        </Details>
      )}
      {p.cap !== null && (
        <>
          <div className="metrics">
            <div>
              <strong>{money(p.unit)}</strong>
              <span>per milestone</span>
            </div>
            <div>
              <strong>{money(p.cap)}</strong>
              <span>pledge cap</span>
            </div>
            <div>
              <strong>{money(p.used)}</strong>
              <span>approved to date</span>
            </div>
          </div>
          <p>
            One qualifying scheduled day per milestone. {label(p.approver ?? '')} approval.{' '}
            {p.state === 'pledged'
              ? money((p.cap ?? 0) - p.used) + ' remains in this pledge.'
              : ''}
          </p>
        </>
      )}
      {p.role === 'sponsor' && !p.revoked && ['proposed', 'draft'].includes(p.state) && (
        <Form
          onSave={(d) =>
            terms(
              'propose',
              cents(field(d, 'cap')),
              cents(field(d, 'unit')),
              field(d, 'approval'),
            )
          }
        >
          <h3>Propose a pledge</h3>
          <p>You keep the money until you pay directly.</p>
          <div className="pair">
            <label>
              Budget cap (USD)
              <input name="cap" inputMode="decimal" placeholder="30.00" required />
            </label>
            <label>
              Per milestone (USD)
              <input name="unit" inputMode="decimal" placeholder="5.00" required />
            </label>
          </div>
          <label>
            Who approves?
            <select name="approval" defaultValue="sponsor">
              <option value="participant">Participant self-attestation</option>
              <option value="sponsor">Sponsor</option>
              {p.has_verifier && <option value="verifier">Verifier</option>}
            </select>
          </label>
          <button>Propose terms</button>
        </Form>
      )}
      {own && p.state === 'proposed' && (
        <Form onSave={() => terms('accept', p.cap, p.unit, p.approver)}>
          <Check name="agree">I accept these amounts and the selected approver.</Check>
          <button>Accept pledge</button>
        </Form>
      )}
      {own &&
        p.state === 'pledged' &&
        g?.state === 'active' &&
        (eligible.length ? (
          <Form
            onSave={(d) =>
              act('submit', { gid: p.gid, day: field(d, 'day') }, 'Milestone submitted.')
            }
          >
            <label>
              Qualifying check-in
              <select name="day">
                {eligible.map((e) => (
                  <option key={e.day}>{e.day}</option>
                ))}
              </select>
            </label>
            <button>Submit milestone</button>
          </Form>
        ) : (
          <p>Record a qualifying check-in on a scheduled day to submit a milestone.</p>
        ))}
      {p.milestones.length > 0 && (
        <div>
          <h3>Milestones</h3>
          {p.milestones.map((m) => (
            <Reward act={act} key={m.id} p={p} m={m} />
          ))}
        </div>
      )}
      {p.role === 'sponsor' && p.state !== 'canceled' && (
        <Details title="Cancel future pledge">
          <p>Approved and previously paid milestones keep their history.</p>
          <Action danger onClick={() => terms('cancel', null, null, null)}>
            Cancel remaining pledge
          </Action>
        </Details>
      )}
      {own && !p.revoked && (p.sponsor || p.verifier || p.invites.length > 0) && (
        <Details title="Withdraw sharing">
          <Form
            onSave={() =>
              act('goal_update', { gid: p.gid, action: 'revoke' }, 'Sharing withdrawn.')
            }
          >
            <Check name="withdraw">
              Close this agreement and revoke access. The sponsor keeps only minimal approved
              payment records until you delete the goal.
            </Check>
            <button className="danger">Revoke sharing</button>
          </Form>
        </Details>
      )}
      {p.revoked && <p>Sharing withdrawn. Future pledge capacity is closed.</p>}
    </section>
  );
}
