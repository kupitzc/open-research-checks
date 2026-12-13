begin;
create schema spare;
revoke all on schema spare from public, anon, authenticated;

create table spare.members (
 id uuid primary key references auth.users on delete cascade,
 region text not null check(region in ('CA','NV')),
 consent_at timestamptz not null default now(), policy_version text not null default '2026-12-02'
);
create table spare.goals (
 id uuid primary key default gen_random_uuid(), owner_id uuid not null references spare.members on delete cascade,
 kind text not null check(kind in ('recovery','fitness')), starts date not null, ends date not null,
 tz text not null, boundary int not null check(boundary between 0 and 23),
 weekdays int[] not null check(cardinality(weekdays) between 1 and 7 and weekdays <@ array[1,2,3,4,5,6,7]),
 target int not null check(target between 0 and 1440), self_cents int not null check(self_cents between 0 and 100000000),
 self_paused boolean not null default false, reward_label text not null default '' check(length(reward_label)<=70),
 state text not null default 'active' check(state in ('active','paused','ended')),
 destination text not null default '', method text not null default 'Arrange privately' check(method in ('Arrange privately','Cash','Bank transfer','Venmo')),
 created_at timestamptz not null default now(), check(ends>=starts and ends-starts<=365)
);
create table spare.events (
 goal_id uuid not null references spare.goals on delete cascade, day date not null,
 result text not null check(result in ('met','slip','pause','session','rest')), minutes int not null check(minutes between 0 and 1440),
 primary key(goal_id,day)
);
create table spare.plans (
 goal_id uuid primary key references spare.goals on delete cascade,
 sponsor uuid references spare.members on delete set null, verifier uuid references spare.members on delete set null,
 sponsor_kind boolean not null default false, verifier_kind boolean not null default false,
 first_sponsor_invite_at timestamptz, first_sponsor_claim_at timestamptz,
 sponsor_consent_at timestamptz, verifier_consent_at timestamptz,
 cap int check(cap between 1 and 100000000), unit int check(unit between 1 and cap),
 approver text check(approver in ('participant','sponsor','verifier')),
 state text not null default 'draft' check(state in ('draft','proposed','pledged','canceled')),
 revoked boolean not null default false, terms_at timestamptz, canceled_at timestamptz
);
create table spare.invites (
 goal_id uuid not null references spare.goals on delete cascade,
 role text not null check(role in ('sponsor','verifier')), digest bytea not null unique,
 claimant uuid references spare.members on delete cascade, expires timestamptz not null,
 primary key(goal_id,role)
);
create table spare.milestones (
 id uuid primary key default gen_random_uuid(), goal_id uuid not null references spare.goals on delete cascade,
 day date not null, amount int not null check(amount>0), state text not null default 'submitted'
 check(state in ('submitted','clarify','declined','approved','sent','received','disputed')),
 submitted_at timestamptz not null default now(), approved_at timestamptz, sent_at timestamptz, received_at timestamptz, disputed_at timestamptz,
 unique(goal_id,day)
);
create table spare.decisions (
 id bigint generated always as identity primary key, milestone uuid not null references spare.milestones on delete cascade,
 by_role text not null, outcome text not null, reason text not null check(length(reason)<=140), decided_at timestamptz not null default now()
);
create table spare.notices (
 id bigint generated always as identity primary key, member uuid not null references spare.members on delete cascade, deleted_goal uuid not null,
 created_at timestamptz not null default now()
);
create table spare.support_operators (member uuid primary key references auth.users on delete cascade);
create table spare.support (
 id uuid primary key default gen_random_uuid(), secret_hash bytea unique not null, member uuid references auth.users on delete set null,
 category text not null check(category in ('Support','Privacy request','Appeal')), message text not null check(length(message) between 1 and 600),
 reply text, handling_minutes int check(handling_minutes>=0), created_at timestamptz not null default now(), replied_at timestamptz
);
do $$ declare t text; begin
 foreach t in array array['members','goals','events','plans','invites','milestones','decisions','support','notices','support_operators'] loop
 execute format('alter table spare.%I enable row level security',t);
 end loop;
end $$;
revoke all on all tables in schema spare from public,anon,authenticated;
revoke all on all sequences in schema spare from public,anon,authenticated;

create function spare.actor() returns uuid language plpgsql stable set search_path='' as $$
declare u uuid:=auth.uid(); begin
 if u is null or not exists(select from spare.members where id=u) then raise exception 'Sign in and complete enrollment.'; end if;
 return u;
end $$;
create function spare.today(g spare.goals) returns date language sql stable set search_path='' as $$
 select ((now() at time zone g.tz)-make_interval(hours=>g.boundary))::date
$$;
create function spare.secret() returns text language sql volatile set search_path='' as $$
 select replace(gen_random_uuid()::text||gen_random_uuid()::text,'-','')
$$;
create function public.spare_enroll(region text, acknowledged boolean) returns void language plpgsql security definer set search_path='' as $$
begin
 if acknowledged is not true or region not in ('CA','NV') or region is null then raise exception 'Adult eligibility and collection consent are required.'; end if;
 insert into spare.members(id,region) values(auth.uid(),region) on conflict(id) do nothing;
end $$;

create function public.spare_create_goal(kind text, starts date, ends date, tz text, boundary int, weekdays int[], target int, self_cents int, reward_label text)
returns uuid language plpgsql security definer set search_path='' as $$
declare gid uuid; u uuid:=spare.actor(); begin
 if not exists(select from pg_timezone_names z where z.name=tz) then raise exception 'Choose a valid time zone.'; end if;
 if kind='recovery' and target<>0 then raise exception 'Recovery uses day reports.'; end if;
 insert into spare.goals(owner_id,kind,starts,ends,tz,boundary,weekdays,target,self_cents,reward_label)
 values(u,kind,starts,ends,tz,boundary,weekdays,target,self_cents,trim(reward_label)) returning id into gid;
 insert into spare.plans(goal_id) values(gid); return gid;
end $$;

create function spare.owned(gid uuid) returns spare.goals language plpgsql set search_path='' as $$
declare g spare.goals; begin
 select * into g from spare.goals where id=gid and owner_id=spare.actor() for update;
 if not found then raise exception 'Goal unavailable.'; end if; return g;
end $$;
create function public.spare_goal_update(gid uuid, action text, value text default '', cents int default 0) returns void language plpgsql security definer set search_path='' as $$
declare g spare.goals:=spare.owned(gid); begin
 case action
 when 'state' then
   if value not in ('paused','active','ended') or g.state='ended' then raise exception 'Goal is closed.'; end if;
   update spare.goals set state=value where id=gid;
   if value='ended' then
    update spare.plans set state='canceled',canceled_at=coalesce(canceled_at,now()) where goal_id=gid;
    delete from spare.invites where goal_id=gid;
   end if;
 when 'self_pause' then
   if value not in ('pause','resume') then raise exception 'Choose pause or resume.'; end if;
   update spare.goals set self_paused=(value='pause') where id=gid;
 when 'self' then update spare.goals set self_cents=cents,reward_label=trim(value),self_paused=false where id=gid;
 when 'destination' then
   if value<>'' and value !~ '^https://(paypal\.me/[a-zA-Z0-9]{1,20}|cash\.app/(\$[a-zA-Z0-9_]{1,32}|request/[a-zA-Z0-9_-]{1,180}))$' then raise exception 'Use a supported recipient link.'; end if;
   update spare.goals set destination=value where id=gid;
 when 'method' then update spare.goals set method=value where id=gid;
 when 'revoke' then
   update spare.plans set revoked=true,state='canceled',canceled_at=coalesce(canceled_at,now()) where goal_id=gid;
   delete from spare.invites where goal_id=gid;
 when 'delete' then
   if value is distinct from 'DELETE' then raise exception 'Confirm deletion.'; end if;
   insert into spare.notices(member,deleted_goal) select unnest(array_remove(array[sponsor,verifier],null)),gid from spare.plans where goal_id=gid;
   delete from spare.goals where id=gid;
 else raise exception 'Unknown action.'; end case;
end $$;

create function public.spare_event(gid uuid, day date, result text, minutes int default 0) returns void language plpgsql security definer set search_path='' as $$
declare g spare.goals:=spare.owned(gid); begin
 if day is null or day<g.starts or day>least(g.ends,spare.today(g)) then raise exception 'Choose an elapsed goal day.'; end if;
 if result='unknown' then delete from spare.events e where e.goal_id=gid and e.day=spare_event.day; return; end if;
 if g.kind='recovery' and result not in ('met','slip','pause') or g.kind='fitness' and result not in ('session','rest','pause') then raise exception 'Choose a valid report.'; end if;
 insert into spare.events values(gid,day,result,case when result='session' then minutes else 0 end)
 on conflict on constraint events_pkey do update set result=excluded.result,minutes=excluded.minutes;
end $$;

create function public.spare_invite(gid uuid, role_name text, action text, share_kind boolean default false, expected uuid default null)
returns text language plpgsql security definer set search_path='' as $$
declare g spare.goals:=spare.owned(gid); p spare.plans; i spare.invites; token text; begin
 select * into p from spare.plans where goal_id=gid for update;
 if role_name not in ('sponsor','verifier') or p.revoked or g.state='ended' or p.state='canceled' then raise exception 'Invitation unavailable.'; end if;
 if (role_name='sponsor' and p.sponsor is not null) or (role_name='verifier' and p.verifier is not null) then raise exception 'Role already filled.'; end if;
 case action
 when 'issue' then
   if role_name='sponsor' then update spare.plans set first_sponsor_invite_at=coalesce(first_sponsor_invite_at,now()) where goal_id=gid; end if;
   token:=spare.secret();
   insert into spare.invites values(gid,role_name,sha256(convert_to(token,'UTF8')),null,now()+interval '48 hours')
   on conflict(goal_id,role) do update set digest=excluded.digest,claimant=null,expires=excluded.expires;
   return token;
 when 'revoke' then delete from spare.invites where goal_id=gid and role=role_name;
 when 'confirm' then
   select * into i from spare.invites where goal_id=gid and role=role_name and expires>now() for update;
   if i.claimant is null or i.claimant is distinct from expected or i.claimant in (coalesce(p.sponsor,g.owner_id),coalesce(p.verifier,g.owner_id),g.owner_id) then raise exception 'Review the current claimant.'; end if;
   if role_name='sponsor' then update spare.plans set sponsor=i.claimant,sponsor_kind=share_kind,sponsor_consent_at=now() where goal_id=gid;
   else update spare.plans set verifier=i.claimant,verifier_kind=share_kind,verifier_consent_at=now() where goal_id=gid; end if;
   delete from spare.invites where goal_id=gid and role=role_name;
 else raise exception 'Unknown invitation action.'; end case; return null;
end $$;
create function public.spare_claim(token text) returns void language plpgsql security definer set search_path='' as $$
declare u uuid:=spare.actor(); i spare.invites; begin
 -- All relationship mutations acquire the goal lock before locking the invitation.
 perform 1 from spare.goals g join spare.invites i0 on i0.goal_id=g.id where i0.digest=sha256(convert_to(token,'UTF8')) for update of g;
 select * into i from spare.invites where digest=sha256(convert_to(token,'UTF8')) and expires>now() and claimant is null for update;
 if not found or exists(select from spare.goals where id=i.goal_id and owner_id=u)
 or exists(select from spare.plans where goal_id=i.goal_id and (revoked or u=sponsor or u=verifier)) then raise exception 'Invitation unavailable.'; end if;
 update spare.invites set claimant=u where goal_id=i.goal_id and role=i.role;
 if i.role='sponsor' then update spare.plans set first_sponsor_claim_at=coalesce(first_sponsor_claim_at,now()) where goal_id=i.goal_id; end if;
end $$;

create function public.spare_terms(gid uuid, action text, cap_cents int default null, unit_cents int default null, approval text default null)
returns void language plpgsql security definer set search_path='' as $$
declare u uuid:=spare.actor(); g spare.goals; p spare.plans; begin
 select * into g from spare.goals where id=gid for update;
 select * into p from spare.plans where goal_id=gid for update;
 if not found or p.revoked then raise exception 'Agreement unavailable.'; end if;
 case action
 when 'propose' then
  if p.sponsor is distinct from u or p.state not in ('draft','proposed') or cap_cents is null or unit_cents is null or approval is null or approval='verifier' and p.verifier is null then raise exception 'Terms unavailable.'; end if;
  update spare.plans set cap=cap_cents,unit=unit_cents,approver=approval,state='proposed' where goal_id=gid;
 when 'accept' then
  if g.owner_id<>u or p.state<>'proposed' or p.cap is distinct from cap_cents or p.unit is distinct from unit_cents or p.approver is distinct from approval then raise exception 'Reload and review the current terms.'; end if;
  update spare.plans set state='pledged',terms_at=now() where goal_id=gid;
 when 'cancel' then
  if p.sponsor is distinct from u then raise exception 'Sponsor access required.'; end if;
  update spare.plans set state='canceled',canceled_at=coalesce(canceled_at,now()) where goal_id=gid;
 else raise exception 'Unknown agreement action.'; end case;
end $$;

create function public.spare_submit(gid uuid, day date) returns uuid language plpgsql security definer set search_path='' as $$
declare g spare.goals:=spare.owned(gid); p spare.plans; e spare.events; mid uuid; begin
 select * into p from spare.plans where goal_id=gid for update;
 select * into e from spare.events where goal_id=gid and events.day=spare_submit.day;
 if g.state<>'active' or p.state<>'pledged' or p.revoked or not (extract(isodow from day)::int=any(g.weekdays))
 or not coalesce(e.result='met' or e.result='session' and e.minutes>=g.target,false) then raise exception 'Record a qualifying scheduled day under an active pledge.'; end if;
 insert into spare.milestones(goal_id,day,amount) values(gid,day,p.unit)
 on conflict on constraint milestones_goal_id_day_key do update set state=case when milestones.state='clarify' then 'submitted' else milestones.state end
 returning id into mid; return mid;
end $$;

create function public.spare_decide(mid uuid, outcome text, reason text default '') returns void language plpgsql security definer set search_path='' as $$
declare u uuid:=spare.actor(); p spare.plans; g spare.goals; m spare.milestones; used bigint; begin
 select g0.* into g from spare.goals g0 join spare.milestones m0 on m0.goal_id=g0.id where m0.id=mid for update of g0;
 select * into p from spare.plans where goal_id=g.id for update;
 select * into m from spare.milestones where id=mid for update;
 if not found or p.revoked or (case p.approver when 'participant' then g.owner_id when 'sponsor' then p.sponsor when 'verifier' then p.verifier end) is distinct from u then raise exception 'Approval unavailable.'; end if;
 if m.state=outcome then return; end if;
 if outcome not in ('approved','declined','clarify') or m.state<>'submitted' or p.state<>'pledged' then raise exception 'Decision unavailable.'; end if;
 if outcome='approved' then
  if not exists(select from spare.events e where e.goal_id=g.id and e.day=m.day and
   (e.result='met' or e.result='session' and e.minutes>=g.target)) then
   raise exception 'This milestone is no longer eligible. Ask the participant to review it.';
  end if;
  select coalesce(sum(amount),0) into used from spare.milestones where goal_id=g.id and approved_at is not null;
  if used+m.amount>p.cap then raise exception 'The remaining pledge cannot cover this milestone.'; end if;
 end if;
 update spare.milestones set state=outcome,approved_at=case when outcome='approved' then now() end where id=mid;
 insert into spare.decisions(milestone,by_role,outcome,reason) values(mid,p.approver,outcome,trim(reason));
end $$;

create function public.spare_ack(mid uuid, outcome text) returns void language plpgsql security definer set search_path='' as $$
declare u uuid:=spare.actor(); m spare.milestones; p spare.plans; g spare.goals; begin
 select g0.* into g from spare.goals g0 join spare.milestones m0 on m0.goal_id=g0.id where m0.id=mid for update of g0;
 select * into p from spare.plans where goal_id=g.id;
 select * into m from spare.milestones where id=mid for update;
 if not found or (outcome='sent' and p.sponsor is distinct from u) or (outcome in ('received','disputed') and g.owner_id<>u) then raise exception 'Acknowledgement unavailable.'; end if;
 if outcome=m.state and outcome in ('sent','received','disputed') then return; end if;
 if outcome='sent' and m.state='approved' then update spare.milestones set state=outcome,sent_at=now() where id=mid;
 elsif outcome='received' and m.state in ('sent','disputed') then update spare.milestones set state=outcome,received_at=now() where id=mid;
 elsif outcome='disputed' and m.state='sent' then update spare.milestones set state=outcome,disputed_at=now() where id=mid;
 else raise exception 'Acknowledgement unavailable.'; end if;
end $$;

create function spare.email_for(who uuid) returns text language sql stable set search_path='' as $$
 select email::text from auth.users where id=who
$$;
create function spare.plan_view(g spare.goals, p spare.plans, viewer uuid)
returns jsonb language plpgsql stable set search_path='' as $$
declare own boolean:=viewer=g.owner_id; s boolean:=viewer is not distinct from p.sponsor;
 v boolean:=viewer is not distinct from p.verifier; records jsonb; used bigint; begin
 select coalesce(sum(amount),0) into used from spare.milestones where goal_id=g.id and approved_at is not null;
 select coalesce(jsonb_agg(jsonb_build_object(
   'id',m.id,'day',case when own or not p.revoked then m.day end,'amount',m.amount,
   'state',case when v and m.approved_at is not null then 'approved' else m.state end,
   'submitted_at',case when own or not p.revoked then m.submitted_at end,'approved_at',m.approved_at,
   'sent_at',case when own or s then m.sent_at end,'received_at',case when own or s then m.received_at end,
   'disputed_at',case when own or s then m.disputed_at end,
   'decisions',case when own or not p.revoked then (select coalesce(jsonb_agg(to_jsonb(d)-'id'-'milestone' order by d.id),'[]'::jsonb) from spare.decisions d where d.milestone=m.id) else '[]'::jsonb end
 ) order by m.day desc),'[]'::jsonb) into records from spare.milestones m
 where m.goal_id=g.id and (own or not p.revoked or s and m.approved_at is not null);
 return jsonb_build_object('gid',g.id,'role',case when own then 'participant' when s then 'sponsor' else 'verifier' end,
 'kind',case when own or not p.revoked and (s and p.sponsor_kind or v and p.verifier_kind) then g.kind end,
 'recipient',case when own or not p.revoked and s then spare.email_for(g.owner_id) end,
 'sponsor',case when own or s then spare.email_for(p.sponsor) end,
 'verifier',case when own or v then spare.email_for(p.verifier) end,'has_verifier',p.verifier is not null,
 'sponsor_kind',case when own then p.sponsor_kind end,'verifier_kind',case when own then p.verifier_kind end,
 'sponsor_consent_at',case when own then p.sponsor_consent_at end,'verifier_consent_at',case when own then p.verifier_consent_at end,
 'state',p.state,'cap',p.cap,'unit',p.unit,'approver',p.approver,'used',used,'revoked',p.revoked,
 'terms_at',p.terms_at,'canceled_at',p.canceled_at,'milestones',records,
 'destination',case when own or s and not p.revoked and exists(select from spare.milestones where goal_id=g.id and state='approved') then g.destination end,
 'method',case when own or s and not p.revoked and exists(select from spare.milestones where goal_id=g.id and state='approved') then g.method end,
 'invites',case when own then (select coalesce(jsonb_agg(jsonb_build_object('role',i.role,'claimant',i.claimant,'email',spare.email_for(i.claimant),'expires',i.expires)),'[]'::jsonb) from spare.invites i where i.goal_id=g.id and i.expires>now()) else '[]'::jsonb end);
end $$;
create function public.spare_home() returns jsonb language plpgsql stable security definer set search_path='' as $$
declare u uuid:=auth.uid(); member spare.members; begin
 if u is null then raise exception 'Sign in required.'; end if;
 select * into member from spare.members where id=u;
 if not found then return jsonb_build_object('member',null,'goals','[]'::jsonb,'plans','[]'::jsonb,'notices','[]'::jsonb); end if;
 return jsonb_build_object('member',to_jsonb(member),'goals',(select coalesce(jsonb_agg(to_jsonb(g)||jsonb_build_object(
 'today',spare.today(g),'events',(select coalesce(jsonb_agg(to_jsonb(e)-'goal_id' order by e.day desc),'[]'::jsonb) from spare.events e where e.goal_id=g.id)) order by g.created_at desc),'[]'::jsonb) from spare.goals g where g.owner_id=u),
 'plans',(select coalesce(jsonb_agg(spare.plan_view(g,p,u) order by g.created_at desc),'[]'::jsonb) from spare.goals g join spare.plans p on p.goal_id=g.id
 where g.owner_id=u or p.sponsor=u and (not p.revoked or exists(select from spare.milestones m where m.goal_id=g.id and m.approved_at is not null)) or p.verifier=u and not p.revoked),
 'notices',(select coalesce(jsonb_agg(jsonb_build_object('at',created_at,'goal_id',deleted_goal) order by created_at desc),'[]'::jsonb) from spare.notices where notices.member=u));
end $$;
create function public.spare_delete_account(confirmation text) returns void language plpgsql security definer set search_path='' as $$
declare u uuid:=auth.uid(); begin
 if u is null or confirmation is distinct from 'DELETE' then raise exception 'Confirm account deletion.'; end if;
 insert into spare.notices(member,deleted_goal) select unnest(array_remove(array[p.sponsor,p.verifier],null)),g.id from spare.plans p join spare.goals g on g.id=p.goal_id where g.owner_id=u;
 update spare.plans set state='canceled',canceled_at=coalesce(canceled_at,now()) where sponsor=u or verifier=u and approver='verifier';
 delete from spare.support where member=u;
 delete from auth.users where id=u;
end $$;

create function public.spare_support_open(topic text, body text) returns text language plpgsql security definer set search_path='' as $$
declare token text:=spare.secret(); begin
 if length(trim(body)) not between 1 and 600 then raise exception 'Enter a brief support request.'; end if;
 insert into spare.support(secret_hash,member,category,message) values(sha256(convert_to(token,'UTF8')),auth.uid(),topic,trim(body));
 return token;
end $$;
create function public.spare_support_read(code text) returns jsonb language sql stable security definer set search_path='' as $$
 select jsonb_build_object('category',category,'created_at',created_at,'reply',reply,'replied_at',replied_at)
 from spare.support where secret_hash=sha256(convert_to(code,'UTF8'))
$$;
create function public.spare_support_queue() returns jsonb language plpgsql stable security definer set search_path='' as $$
begin
 if not exists(select from spare.support_operators where member=auth.uid()) then return null; end if;
 return (select coalesce(jsonb_agg(to_jsonb(q) order by q.created_at),'[]'::jsonb) from (
  select id,category,message,created_at,spare.email_for(member) as requester
  from spare.support where replied_at is null order by created_at limit 50
 ) q);
end $$;
create function public.spare_support_reply(ticket uuid, answer text, minutes int) returns void language plpgsql security definer set search_path='' as $$
begin
 if not exists(select from spare.support_operators where member=auth.uid()) then raise exception 'Operator access required.'; end if;
 if length(trim(answer)) not between 1 and 2000 or answer is null or minutes is null or minutes<0 then raise exception 'Enter a reply and handling minutes.'; end if;
 update spare.support set reply=trim(answer),replied_at=now(),handling_minutes=minutes where id=ticket and replied_at is null;
 if not found then raise exception 'This request has already been handled or removed.'; end if;
end $$;
create function public.spare_export() returns jsonb language sql stable security definer set search_path='' as $$
 select public.spare_home() || jsonb_build_object('support_requests',(
  select coalesce(jsonb_agg(jsonb_build_object('category',category,'message',message,'created_at',created_at,'reply',reply,'replied_at',replied_at) order by created_at),'[]'::jsonb)
  from spare.support where member=auth.uid()))
$$;
-- Only named, access-checked RPCs are reachable. No client role can enter spare.
revoke all on all functions in schema spare from public,anon,authenticated;
do $$ declare f record; begin
 for f in select p.oid::regprocedure as signature,p.proname from pg_proc p join pg_namespace n on n.oid=p.pronamespace
 where n.nspname='public' and left(p.proname,6)='spare_' loop
 execute format('revoke all on function %s from public,anon,authenticated',f.signature);
 execute format('grant execute on function %s to authenticated',f.signature);
 if f.proname in ('spare_support_open','spare_support_read') then execute format('grant execute on function %s to anon',f.signature); end if;
 end loop;
end $$;
notify pgrst,'reload schema';
commit;
