-- Run as the project operator in Supabase SQL Editor.
-- One-time setup: find your own verified Google Auth user in the Supabase Authentication dashboard.
-- Copy its User UID and replace the placeholder before running the next line alone.
-- insert into spare.support_operators(member) values ('YOUR-VERIFIED-USER-UUID') on conflict do nothing;
-- Support then displays the operator inbox in the app for that account.

-- Queue: no codes are stored in recoverable form. A signed-in ticket includes its account ID.
select id, member, category, message, created_at, replied_at
from spare.support order by (replied_at is not null), created_at;

-- Replace placeholders, then execute this statement separately to answer a ticket.
-- update spare.support set reply = 'Your answer', replied_at = now(), handling_minutes = 5
-- where id = 'the-ticket-uuid';

-- Aggregate first-use funnel over retained agreements. One row per participant goal.
-- Deletion removes the agreement from every stage. No tracking beacons or external analytics.
with stages as (
 select p.goal_id, p.first_sponsor_invite_at is not null invited,
 p.first_sponsor_claim_at is not null claimed, p.sponsor_consent_at is not null confirmed,
 p.terms_at is not null accepted, count(m.id)>0 submitted,
 count(m.approved_at)>0 approved, count(m.sent_at)>0 sender_reported, count(m.received_at)>0 recipient_confirmed
 from spare.plans p left join spare.milestones m on m.goal_id=p.goal_id
 group by p.goal_id
), totals as (
 select count(*) filter(where invited) invited, count(*) filter(where claimed) claimed,
 count(*) filter(where confirmed) confirmed, count(*) filter(where accepted) accepted,
 count(*) filter(where submitted) submitted, count(*) filter(where approved) approved,
 count(*) filter(where sender_reported) sender_reported, count(*) filter(where recipient_confirmed) recipient_confirmed
 from stages
)
select *, invited-claimed invite_dropoff, claimed-confirmed confirmation_dropoff,
 confirmed-accepted pledge_dropoff, accepted-submitted submission_dropoff, submitted-approved approval_dropoff,
 approved-sender_reported sender_dropoff, sender_reported-recipient_confirmed receipt_dropoff from totals;

select count(*) as requests, count(replied_at) as answered, sum(handling_minutes) as recorded_staff_minutes,
 avg(replied_at-created_at) as average_elapsed_to_reply from spare.support;

