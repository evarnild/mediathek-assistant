// Who is who in the kit's records. Pure: no git, no fs.
// A maintainer is a handle plus the git-email hashes that are theirs plus the
// computers they use. A record names `<handle>@<computer>` (the "person").
import { createHash } from 'node:crypto';

const WORD = /^[a-z0-9-]+$/;
const HASH = /^sha256:[0-9a-f]{64}$/;

/** SHA-256 of the lowercased, trimmed email, as `sha256:<hex>`. Pseudonymisation, not secrecy. */
export function hashEmail(email) {
  const h = createHash('sha256').update(String(email).trim().toLowerCase()).digest('hex');
  return `sha256:${h}`;
}

/**
 * Parses maintainers.yml text. Each `maintainers:` item is
 * `<handle>  sha256:<hex>  <computer>[,<computer>...]`; one line per email,
 * so a handle with two emails has two lines. A plain email is rejected: the
 * repo is public and the list never holds an address.
 *
 * @returns {{people: {handle:string, hash:string, computers:string[]}[], errors: string[]}}
 */
export function parseMaintainers(text) {
  // Own tiny reader (not parseMetadata): intent-check-lib imports this file.
  const items = [];
  let inList = false;
  for (const raw of String(text ?? '').split(/\r?\n/)) {
    const line = raw.replace(/(^|\s)#.*$/, '');
    if (!line.trim()) continue;
    const item = /^\s+-\s+(.*)$/.exec(line);
    if (item && inList) items.push(item[1].trim());
    else inList = /^maintainers:\s*$/.test(line);
  }
  const people = [];
  const errors = [];
  for (const item of items) {
    const [handle, hash, computers] = item.trim().split(/\s+/);
    const labels = (computers ?? '').split(',');
    if (!handle || !WORD.test(handle)) errors.push(`handle "${handle}" must match [a-z0-9-]+`);
    else if (!hash || !HASH.test(hash)) errors.push(`${handle}: the email must be a sha256:<64 hex> hash, never an address`);
    else if (!computers || !labels.every((c) => WORD.test(c))) errors.push(`${handle}: computers must be [a-z0-9-]+ labels, comma separated`);
    else people.push({ handle, hash, computers: labels });
  }
  return { people, errors };
}

/** Merges lists (main's and the checked tree's): the union of valid entries. */
export function unionPeople(...lists) {
  const seen = new Set();
  const out = [];
  for (const list of lists) {
    for (const p of list ?? []) {
      const key = `${p.handle} ${p.hash} ${p.computers.join(',')}`;
      if (!seen.has(key)) {
        seen.add(key);
        out.push(p);
      }
    }
  }
  return out;
}

/** True when `<handle>@<computer>` is in the list. */
export function isKnownPerson(people, who) {
  const m = /^([a-z0-9-]+)@([a-z0-9-]+)$/.exec(who ?? '');
  if (!m) return false;
  return people.some((p) => p.handle === m[1] && p.computers.includes(m[2]));
}

/**
 * Resolves this clone's person from its git email and `mediathek-assistant.computer`.
 * Each failure names what is missing and the fix; there is no fallback.
 *
 * @returns {{ok:true, who:string, handle:string, computer:string}|{ok:false, error:string}}
 */
export function resolvePerson({ email, computer, people }) {
  const fail = (error) => ({ ok: false, error });
  if (!computer) {
    return fail('This clone has no computer name. Run: git config mediathek-assistant.computer <label> (a label from maintainers.yml, e.g. new-laptop).');
  }
  if (!email) return fail('git config user.email is not set; the maintainer cannot be found.');
  const hash = hashEmail(email);
  const mine = people.filter((p) => p.hash === hash);
  if (mine.length === 0) {
    return fail(`This git email is not in maintainers.yml. Run: npm run whoami -- --hash, and add the line it prints.`);
  }
  const owner = mine.find((p) => p.computers.includes(computer));
  if (!owner) {
    return fail(`The computer "${computer}" is not listed for ${mine[0].handle} in maintainers.yml (${mine[0].computers.join(', ')}). Fix mediathek-assistant.computer or add the label.`);
  }
  return { ok: true, who: `${owner.handle}@${computer}`, handle: owner.handle, computer };
}

/** `YYYY-MM-DDTHH:MMZ`, UTC, to the minute. */
export function formatStamp(date) {
  return date.toISOString().slice(0, 16) + 'Z';
}

/** The stamp of the current moment, from an injectable clock. */
export const stampNow = (now = () => new Date()) => formatStamp(now());

const STAMP_RE = /^(\d{4}-\d{2}-\d{2})T([01]\d|2[0-3]):([0-5]\d)Z$/;

/** A valid `YYYY-MM-DDTHH:MMZ` (hours 00-23, minutes 00-59, no seconds or offset). */
export const isStamp = (s) => typeof s === 'string' && STAMP_RE.test(s);

const NAMED_RE = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z)( by-agent)? ([a-z0-9-]+@[a-z0-9-]+)$/;

/**
 * Parses a B4 value: `<stamp> <who>` or `<stamp> by-agent <who>`.
 * @returns {{stamp:string, date:string, by:'owner'|'agent', who:string}|null}
 */
export function parseNamedStamp(value) {
  const m = typeof value === 'string' ? NAMED_RE.exec(value) : null;
  if (!m || !isStamp(m[1])) return null;
  return { stamp: m[1], date: m[1].slice(0, 10), by: m[2] ? 'agent' : 'owner', who: m[3] };
}

/** A self-written value: `<stamp> <who>`. */
export const selfValue = (stamp, who) => `${stamp} ${who}`;
/** An agent-written value: `<stamp> by-agent <who>`. */
export const agentValue = (stamp, who) => `${stamp} by-agent ${who}`;
