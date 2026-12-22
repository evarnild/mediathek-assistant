// The readers of review.md give the same answers on
// today's layout (earlier rounds below `# Round N (history)`) and on the new
// one (earlier rounds in review-history.md, one line each in `## Earlier
// rounds`), and every committed report still parses. Reads files only, no git.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { routeReasonStated } from './deliver-lib.mjs';
import { reviewPageLink } from './inbox-io.mjs';
import { liveCheckResult, parseReviewHeader } from './intent-check-lib.mjs';
import { parseReviewFields } from './scan-lib.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');

const HEADER = `verdict: escalate
tier: reviewed
reviewed-commit: abc1234
round: 2
sampled: no
run: auto
live-check: done
diff-read: not-needed
sample-result: n/a
`;
const OLD_URL = 'https://example.test/old-page';
const NEW_URL = 'https://example.test/new-page';
const live = (url, result) => `## Live check\n\n- page: ${url}\n- result: ${result}\n`;
const body = (reason) => `## Findings\n\nNone.\n${reason}\n## The change\n\nA change.\n\n${live(NEW_URL, 'pass')}\n## Not checked\n\n- nothing\n`;

/** Today's layout: round 1 sits below `# Round 1 (history)` in the same file. */
const oldLayout = (reason, earlier) =>
  `<!-- generated-by: mediathek-assistant/review@0.3.0 -->\n# §9 review, round 2 — T\n\n${HEADER}\n${body(reason)}\n# Round 1 (history)\n\n- verdict: rework\n${earlier}\n${live(OLD_URL, 'fail')}`;
/** The new layout: the same current round, earlier ones one line each. */
const newLayout = (reason, earlier) =>
  `<!-- generated-by: mediathek-assistant/review@0.4.0 -->\n# §9 review, round 2 — T\n\n**What changed.** x\n**Verdict.** escalate\n**You.** read it\n\n${HEADER}\n${body(reason)}\n## Earlier rounds\n\n- r1: rework — ${earlier.replace(/\n/g, ' ')}\n\n---\nEvidence: x\n\n## Passes\n\n| 1 | Intent | pass |\n`;

const readers = (text) => ({
  header: parseReviewHeader(text),
  fields: parseReviewFields(text),
  live: liveCheckResult(text),
  route: routeReasonStated(text),
  page: reviewPageLink(text),
});

describe('blank lines between the three plain lines change no reader', () => {
  const plain = (sep) => newLayout('', 'x').replace('**What changed.** x\n**Verdict.** escalate\n**You.** read it', `**What changed.** x${sep}**Verdict.** escalate${sep}**You.** read it`);
  it('the same header, fields, live result, route and page', () => {
    expect(plain('\n\n')).not.toBe(plain('\n'));
    expect(readers(plain('\n\n'))).toEqual(readers(plain('\n')));
    expect(readers(plain('\n\n')).header.verdict).toBe('escalate');
  });
  it('the shipped template reads the same with and without them', () => {
    const t = readFileSync(join(ROOT, 'intents/_templates/review.md'), 'utf8');
    const joined = t.replace(/(\*\*[^\n]*)\r?\n\r?\n(?=\*\*)/g, '$1\n');
    expect(joined).not.toBe(t);
    expect(readers(t)).toEqual(readers(joined));
  });
});

describe('the readers give the same answers on both layouts', () => {
  it('a current round with its own ROUTE reason', () => {
    const reason = 'check:intent ROUTE: reason, the fix is an e2e scenario.\n';
    const a = readers(oldLayout(reason, 'F1 old ROUTE reason: x'));
    const b = readers(newLayout(reason, 'F1 old ROUTE reason: x'));
    expect(b).toEqual(a);
    expect(b.live).toBe('pass');
    expect(b.route).toBe(true);
    expect(b.page).toBe(NEW_URL);
    expect(b.header.verdict).toBe('escalate');
  });

  it('a reason stated only in an earlier round does not count in either', () => {
    const earlier = 'check:intent ROUTE: reason, the earlier round had one.';
    const a = readers(oldLayout('', earlier));
    const b = readers(newLayout('', earlier));
    expect(b).toEqual(a);
    expect(b.route).toBe(false);
  });
});

describe('every committed review.md still parses', () => {
  const dirs = readdirSync(join(ROOT, 'intents'), { withFileTypes: true })
    .filter((d) => d.isDirectory() && !d.name.startsWith('_'))
    .map((d) => join(ROOT, 'intents', d.name, 'review.md'))
    .filter((p) => existsSync(p));

  it('each has a verdict, a tier, a round and a reviewed-commit', () => {
    const bad = [];
    for (const p of dirs) {
      const text = readFileSync(p, 'utf8');
      const f = parseReviewFields(text);
      const h = parseReviewHeader(text);
      if (!/^(attest|escalate|rework)$/.test(f.verdict ?? '') || !f.tier || !f.round || !h['reviewed-commit']) bad.push(p);
    }
    expect(bad).toEqual([]);
  });
});
