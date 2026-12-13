import { useEffect, useState } from 'react';
import { rpc, type Client } from './client';
import { Action, Copy, Form, field } from './controls';
import { errText, type Config } from './types';
type Ticket = {
  id: string;
  category: string;
  message: string;
  created_at: string;
  requester: string | null;
};
function OperatorInbox({ db }: { db: Client }) {
  const [tickets, setTickets] = useState<Ticket[] | null>(null),
    [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    rpc(db, 'support_queue')
      .then((rows) => {
        if (active) setTickets(rows);
      })
      .catch((e) => {
        if (active) setError(errText(e));
      });
    return () => {
      active = false;
    };
  }, [db]);
  if (error) return <p role="alert">{error}</p>;
  if (tickets === null) return null;
  const refresh = async () => setTickets(await rpc(db, 'support_queue'));
  return (
    <section className="card">
      <h2>Support inbox</h2>
      <Action secondary onClick={refresh}>
        Refresh inbox
      </Action>
      {tickets.length === 0 ? (
        <p>No open requests.</p>
      ) : (
        tickets.map((t) => (
          <article className="subcard" key={t.id}>
            <h3>{t.category}</h3>
            <p>
              {new Date(t.created_at).toLocaleString()} · {t.requester ?? 'Signed-out visitor'}
            </p>
            <p>{t.message}</p>
            <Form
              onSave={async (d) => {
                await rpc(db, 'support_reply', {
                  ticket: t.id,
                  answer: field(d, 'reply'),
                  minutes: Number(d.get('minutes')),
                });
                await refresh();
              }}
            >
              <label>
                Reply
                <textarea required name="reply" rows={3} maxLength={2000} />
              </label>
              <small>
                Anyone holding the request code can read the reply. Keep account details out of
                it.
              </small>
              <label>
                Handling minutes
                <input required type="number" name="minutes" min="0" defaultValue="1" />
              </label>
              <button>Save support reply</button>
            </Form>
          </article>
        ))
      )}
    </section>
  );
}
export function Support({ db, signedIn }: { db: Client | null; signedIn: boolean }) {
  const [code, setCode] = useState(''),
    [answer, setAnswer] = useState('');
  return (
    <main className="reading">
      <span className="eyebrow">Help desk</span>
      <h1>Contact support</h1>
      <p>
        Get help, request your data, ask for deletion, or appeal a privacy decision. A private
        request code lets you return here for the reply. Save it somewhere safe.
      </p>
      {db ? (
        <>
          {signedIn && <OperatorInbox db={db} />}
          <section className="card">
            <h2>New request</h2>
            <Form
              onSave={async (d) => {
                setCode(
                  await rpc(db, 'support_open', {
                    topic: field(d, 'topic'),
                    body: field(d, 'body'),
                  }),
                );
                setAnswer('');
              }}
            >
              <label>
                Request type
                <select name="topic">
                  <option>Support</option>
                  <option>Privacy request</option>
                  <option>Appeal</option>
                </select>
              </label>
              <label>
                How can we help?
                <textarea name="body" maxLength={600} required rows={4} />
              </label>
              <small>
                Leave out health details, payment links and credentials. Sign in first for
                account-specific help. Anyone with the code can read the reply.
              </small>
              <button>Submit request</button>
            </Form>
            {code && <Copy value={code} label="Private support code" />}
          </section>
          <section className="card">
            <h2>Read a reply</h2>
            <Form
              onSave={async (d) => {
                const r = await rpc(db, 'support_read', { code: field(d, 'code').trim() });
                setAnswer(
                  r
                    ? r.reply || 'Your request is open. Check here again for a reply.'
                    : 'No request found with this code.',
                );
              }}
            >
              <label>
                Request code
                <input name="code" autoComplete="off" required />
              </label>
              <button>Check reply</button>
            </Form>
            {answer && <p role="status">{answer}</p>}
          </section>
        </>
      ) : (
        <p className="alert">
          Support opens when this installation is connected to its database.
        </p>
      )}
    </main>
  );
}
export function Information({ page, config }: { page: string; config: Config }) {
  if (page === '/terms')
    return (
      <main className="reading">
        <span className="eyebrow">Agreement</span>
        <h1>Terms of use</h1>
        <p>
          Effective December 2, 2026. {config.operator} offers this free beta to adults 18 and
          older in Nevada and California. Participation and sharing are voluntary.
        </p>
        <h2>Personal goals and promises</h2>
        <p>
          Use accurate account information, invite people you know and share only what everyone
          has agreed to see. Keep invitation and support codes private. You can leave a day
          unreported, pause a goal, end a plan or withdraw access. The app records self-reports
          and agreed decisions. It offers no clinical diagnosis, sobriety verification,
          emergency response or treatment service.
        </p>
        <h2>Direct payments</h2>
        <p>
          Sponsors retain their own funds. A pledge is a personal promise. An approval records a
          decision. Sponsors initiate transfers with their chosen payment service or pay another
          way. Provider terms, availability, fees and transfer finality apply. Review the
          recipient and amount. Each party records their own acknowledgement. {config.name}{' '}
          holds no funds and guarantees no payment.
        </p>
        <h2>Your choices</h2>
        <p>
          Cancel unused pledge capacity at any time. Approved milestones retain their history
          until their goal is deleted. Export your records before deletion if you want a copy.
          Use support for account issues or a disputed record. This beta does not charge
          subscription or transfer fees.
        </p>
        <a href="/support">Contact support</a>
      </main>
    );
  return (
    <main className="reading">
      <span className="eyebrow">Privacy</span>
      <h1>Consumer health data privacy policy</h1>
      <p>
        Effective December 2, 2026. {config.operator} operates this voluntary goal and private
        sponsorship service for adults in Nevada and California.
      </p>
      <h2>What we collect and why</h2>
      <p>
        Google sign-in provides a verified identity, email and basic profile to Supabase Auth.
        Enrollment records your selected state, consent time and policy version. You enter the
        goal type, schedule, time zone, day boundary, recovery self-reports or exercise and
        minutes, optional personal reward, and optional recipient payment link. These records
        can reveal health information. We use them to display progress and coordinate the
        agreement you choose. The operator can count completed steps across retained agreements
        and time spent handling support requests.
      </p>
      <p>
        Invited people provide their account identity, pledge terms, decisions, optional short
        reasons and payment acknowledgements. Supabase stores the data and enforces access.
        Cloudflare serves the website. These infrastructure providers may process connection
        details such as IP address and request time. Operators with authorized service access
        can read stored records for support, privacy requests and service operation.
      </p>
      <h2>Who can see what</h2>
      <p>
        Your observations, missing days, minutes and self-held budget are private to your
        account within the app. An invite link expires after 48 hours and makes no private goal
        data visible. A claimant shares their email with the inviting participant for identity
        confirmation. You decide whether to confirm them, and separately whether to share the
        goal type.
      </p>
      <p>
        A confirmed sponsor sees your account email, terms, milestone dates, decisions, short
        shared reasons and payment acknowledgements. They see your payment destination when an
        approved reward is awaiting payment. A confirmed verifier sees terms and submitted
        milestones, dates, decisions and reasons. They see approval without subsequent payment
        activity. The recipient provider receives your browser navigation only when you open a
        direct-payment link. No goal details are added to its URL.
      </p>
      <h2>Your rights and choices</h2>
      <p>
        Use Account to export your available records, including confirmed recipients. In each
        goal you can correct a day, remove your payment link, revoke sharing or delete the goal.
        Withdrawing sharing closes future pledge capacity and removes the verifier’s access.
        Sponsors keep the amounts, statuses and transaction timeline of already approved rewards
        until you delete that goal. Deleting a goal removes its live observations, agreements
        and milestones for all roles. Other confirmed members receive an in-app deletion notice
        identifying the deleted goal by its reference number. They may have previously
        downloaded a copy.
      </p>
      <p>
        Delete your account to withdraw collection consent and remove your identity, owned goals
        and linked support tickets. If you sponsored or verified another participant’s goal, its
        decisions, amounts and acknowledgements stay with that participant, with your account
        link removed. External payment records remain with their provider. Browser sign-in
        credentials are scoped to the tab session. Signing out clears the session. Private
        responses use uncached requests.
      </p>
      <p>
        Use support to ask whether we process your data, identify recipients, stop collection or
        sharing, delete data, or appeal a decision. Keep the request code to retrieve a
        response. Identity verification may be needed. We handle access requests within 45 days
        of authentication and Nevada deletion requests and notices within 30 days. For an
        appeal, choose Appeal in support. We respond in writing through the request code within
        45 days. You can also contact the Nevada Attorney General.{' '}
        <a href="https://ag.nv.gov/Complaints/File_Complaint/" target="_blank" rel="noreferrer">
          Nevada complaint office
        </a>
      </p>
      <h2>Retention, tracking and changes</h2>
      <p>
        Live goal records persist until deletion. Infrastructure logs and backups may persist
        beyond live deletion under provider settings and applicable limits. A deletion request
        also covers applicable processor and backup handling. The service does not sell health
        data, use ads, employ cross-site analytics or track activity across websites. Do Not
        Track signals leave this behavior unchanged. External identity and payment services
        apply their own policies.
      </p>
      <p>
        Public support stores your request, reply, time and a hashed lookup code. Signed-in
        tickets also have an account link. Avoid sensitive information in support messages.
        Request removal through support. We post material changes with a new effective date and
        seek fresh consent before expanding collection or sharing.
      </p>
      <a href="/support">Contact support or file an appeal</a>
    </main>
  );
}
