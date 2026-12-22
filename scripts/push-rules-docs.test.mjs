// every rule that forbids a push names the one allowed (the
// intent's own branch through `npm run push-branch`), the agents that never
// push still say so, nothing allows a raw `git push`, and the push-branch
// sources contain no force. A doc test: it reads the real files.
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, it } from 'node:test';
import { expect } from './expect.mjs';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(join(root, p), 'utf8');
/** A project scaffolded with --no-codex has no .codex/ files to check. */
const withCodex = existsSync(join(root, '.codex'));
const present = (files) => files.filter((f) => withCodex || !f.startsWith('.codex/'));

/** Files that say a caller may push the intent's branch: each must name the command and its limits. */
const CALLERS = present([
  'CLAUDE.md',
  'REVIEW-POLICY.md',
  '.claude/skills/auto/SKILL.md',
  '.claude/skills/spawn/SKILL.md',
  '.claude/skills/review/SKILL.md',
  '.claude/skills/live-check/SKILL.md',
  '.claude/skills/konmari/SKILL.md',
  '.claude/skills/drain/SKILL.md',
  '.claude/agents/mediathek-assistant-implementer.md',
  '.claude/agents/mediathek-assistant-reviewer.md',
  '.codex/agents/mediathek-assistant-implementer.toml',
  'scripts/session-lib.mjs',
]);
/** Files whose agent never pushes. */
const NEVER = present([
  '.claude/agents/mediathek-assistant-konmari.md',
  '.claude/agents/mediathek-assistant-live-checker.md',
  '.codex/agents/mediathek-assistant-konmari.toml',
  '.codex/agents/mediathek-assistant-live-checker.toml',
]);

/** A bare "never push" / "Do NOT push" / "Do not push" that is not followed by the exception within the same sentence. */
export function bareNeverPush(text) {
  const bad = [];
  for (const m of text.matchAll(/(never|do not|do NOT)\s+(merge,\s+)?push\b/gi)) {
    const tail = text.slice(m.index, m.index + 320);
    if (!/push-branch|except|only the intent/i.test(tail)) bad.push(text.slice(m.index, m.index + 80).replace(/\s+/g, ' '));
  }
  return bad;
}

describe('the push rules', () => {
  it('reads the files', () => {
    const files = [...CALLERS, ...NEVER];
    for (const f of files) expect(read(f).length, f).toBeGreaterThan(100);
    expect(files.length).toBeGreaterThanOrEqual(withCodex ? 15 : 12);
  });

  it('every caller file names npm run push-branch', () => {
    for (const f of CALLERS) expect(read(f), f).toContain('push-branch');
  });

  it('no caller file keeps a bare "never push" without the exception', () => {
    // the live-check skill is the checker's brief too: there, "never push" is the rule (plan G2)
    for (const f of CALLERS.filter((x) => x !== '.claude/skills/live-check/SKILL.md')) expect(bareNeverPush(read(f)), f).toEqual([]);
    expect(read('.claude/skills/live-check/SKILL.md')).toMatch(/never push, set a clone's push URL/);
  });

  it('the pattern catches a planted bare rule, and lets the exception through', () => {
    expect(bareNeverPush('Rules:\n- Do NOT push, do NOT merge.')).toHaveLength(1);
    expect(bareNeverPush('never merge, push, rebase or delete a branch')).toHaveLength(1);
    expect(bareNeverPush("never push, except the intent's own branch through `npm run push-branch -- <id>`")).toEqual([]);
  });

  it('the konmari and live-checker agents still say never push', () => {
    for (const f of NEVER) {
      const t = read(f);
      expect(/never[^.]*push|push from nowhere/i.test(t), f).toBe(true);
      expect(t, f).not.toContain('push-branch');
    }
  });

  it('the spawn brief and the implementer brief carry all three limits', () => {
    for (const f of ['scripts/session-lib.mjs', '.claude/agents/mediathek-assistant-implementer.md']) {
      const t = read(f);
      expect(t, f).toMatch(/never forced/);
      expect(t, f).toMatch(/never (\\`)?`?main/);
      expect(t, f).toMatch(/raw \\*`?git push/);
    }
  });

  it('every caller file that states the exception names its limits, including never another branch', () => {
    const stating = CALLERS.filter((f) => /never forced, never (\\)?`?main/i.test(read(f).replace(/\s+/g, ' ')));
    for (const f of present(['CLAUDE.md', 'REVIEW-POLICY.md', '.claude/skills/auto/SKILL.md', '.claude/skills/drain/SKILL.md', '.claude/skills/konmari/SKILL.md', '.codex/agents/mediathek-assistant-implementer.toml'])) {
      expect(stating, f).toContain(f);
    }
    for (const f of stating) expect(read(f).replace(/\s+/g, ' '), f).toMatch(/never (\\)?`?another branch/);
  });

  it('no file allows a git push other than deliver, push-branch and the throwaway test remotes', () => {
    for (const f of [...CALLERS, ...NEVER, '.claude/skills/deliver/SKILL.md']) {
      const text = read(f);
      for (const m of text.matchAll(/git push[^\n]*/g)) {
        const around = text.slice(Math.max(0, m.index - 60), m.index + m[0].length);
        expect(around, `${f}: ${m[0]}`).toMatch(/raw|DISABLED|--delete|origin main|never|forbid|not|nothing/i);
      }
    }
  });

  it('the auto skill names both stops and the push in steps 1, 5, 5a, 8 and 9', () => {
    const t = read('.claude/skills/auto/SKILL.md');
    expect(t).toContain('branch push rejected');
    expect(t).toContain('branch push refused');
    const step = (n) => t.slice(t.search(new RegExp(`^##+ ${n}[. ]`, 'm')));
    for (const n of ['1', '5', '5a', '8', '9']) {
      const from = step(n);
      const next = from.slice(3).search(/^##+ \d/m);
      expect(from.slice(0, next < 0 ? undefined : next + 3), `step ${n}`).toContain('npm run push-branch');
    }
  });

  it('push-branch sources contain no force, mirror, all, tags or + refspec, and were read', () => {
    for (const f of ['scripts/push-branch.mjs', 'scripts/push-branch-lib.mjs']) {
      const code = read(f)
        .split('\n')
        .filter((l) => !/^\s*(\/\/|\*|\/\*)/.test(l))
        .join('\n');
      expect(code.length, f).toBeGreaterThan(300);
      expect(code, f).not.toMatch(/--force|--mirror|--all\b|--tags|--delete|\+refs|'\+/);
    }
  });

  it('settings.json is untouched by this rule: hooks only, no permissions', () => {
    const s = JSON.parse(read('.claude/settings.json'));
    expect(s.permissions).toBeUndefined();
  });
});
