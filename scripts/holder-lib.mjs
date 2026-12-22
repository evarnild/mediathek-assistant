// Who holds an intent. Pure: no git, no fs. The git half is
// holder-io.mjs; `npm run hold` is hold.mjs; spawn-intent.mjs and
// push-branch.mjs use the verdict.
import { insertAfterKey } from './deliver-lib.mjs';

/** The empty holder parses as `[]` (an empty value); a set one is a string. Null when empty. */
export const heldBy = (holder) => (typeof holder === 'string' && holder !== '' ? holder : null);

/**
 * Whether `me` (this clone's `<handle>@<computer>`) may work on the intent:
 * `free` (empty holder: the first /spawn or /auto takes it), `mine`, or
 * `other`, with the refusal text naming who holds it and the handover command
 * (and, given the branch and its pushed age, when origin's copy was last pushed).
 *
 * @returns {{state:'free'|'mine'|'other', holder:string|null, message:string|null}}
 */
export function holderVerdict({ id, holder, me, branch = null, pushedAgo = null }) {
  const who = heldBy(holder);
  if (!who) return { state: 'free', holder: null, message: null };
  if (who === me) return { state: 'mine', holder: who, message: null };
  // when origin has the branch, say how long ago it was pushed and what to do first.
  const message = branch && pushedAgo
    ? `\u00a7${id} is held by ${who} (origin/${branch} pushed ${pushedAgo} ago). To take it over: npm run hold -- ${id} (push from ${who} first if it has unpushed work).`
    : `\u00a7${id} is held by ${who}. To take it over (on the person's explicit request), run on this computer: npm run hold -- ${id}`;
  return { state: 'other', holder: who, message };
}

/**
 * Sets `holder: <who>`: replaces the line when present, otherwise inserts it
 * after `slug:` (never next to the lines a branch edits, so a main-side write
 * merges cleanly). Every other line and ending stays byte for byte.
 */
export function setHolder(text, who) {
  return insertAfterKey(text, 'slug', 'holder', who);
}
