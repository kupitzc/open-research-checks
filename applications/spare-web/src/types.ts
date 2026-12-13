export interface Config {
  name: string;
  operator: string;
  supabaseUrl: string;
  publishableKey: string;
}
export interface DayEvent {
  day: string;
  result: string;
  minutes: number;
}
export interface Goal {
  id: string;
  kind: string;
  starts: string;
  ends: string;
  tz: string;
  boundary: number;
  weekdays: number[];
  target: number;
  self_cents: number;
  self_paused: boolean;
  reward_label: string;
  state: string;
  destination: string;
  method: string;
  today: string;
  events: DayEvent[];
}
export interface Decision {
  by_role: string;
  outcome: string;
  reason: string;
  decided_at: string;
}
export interface Milestone {
  id: string;
  day: string | null;
  amount: number;
  state: string;
  decisions: Decision[];
  approved_at: string | null;
  sent_at: string | null;
  received_at: string | null;
  disputed_at: string | null;
}
export interface Invite {
  role: string;
  email: string | null;
  claimant: string | null;
  expires: string;
}
export interface Plan {
  gid: string;
  role: string;
  kind: string | null;
  recipient: string | null;
  sponsor: string | null;
  verifier: string | null;
  has_verifier: boolean;
  state: string;
  cap: number | null;
  unit: number | null;
  approver: string | null;
  used: number;
  revoked: boolean;
  destination: string | null;
  method: string | null;
  milestones: Milestone[];
  invites: Invite[];
}
export interface Home {
  member: { id: string; region: string; consent_at: string } | null;
  goals: Goal[];
  plans: Plan[];
  notices: { at: string; goal_id: string }[];
}
export type Act = (
  name: string,
  args: Record<string, unknown>,
  success: string,
) => Promise<unknown>;
export const errText = (e: unknown) =>
  e instanceof Error
    ? e.message
    : typeof e === 'object' && e && 'message' in e
      ? String(e.message)
      : 'Please try again.';
export const label = (s: string) =>
  ({
    recovery: 'Recovery',
    fitness: 'Fitness',
    participant: 'Participant',
    sponsor: 'Sponsor',
    verifier: 'Verifier',
    met: 'Goal met',
    slip: 'Slip',
    pause: 'Paused day',
    session: 'Workout',
    rest: 'Rest',
    unknown: 'Unknown',
  })[s] ?? s;
export const statusText = (s: string) =>
  ({
    draft: 'Awaiting pledge',
    proposed: 'Terms proposed',
    pledged: 'Pledged',
    canceled: 'Remaining pledge canceled',
    submitted: 'Milestone submitted',
    clarify: 'Needs clarification',
    declined: 'Declined',
    approved: 'Approved — awaiting sponsor payment',
    sent: 'Sponsor marked sent',
    received: 'Participant confirmed received',
    disputed: 'Disputed / not received',
  })[s] ?? s;
