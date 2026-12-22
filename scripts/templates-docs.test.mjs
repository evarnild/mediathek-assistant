// §124: the intent, spec, plan and review templates,
// their skills, the policy and the readers say the same things. Reads files
// only, no git. Each assertion has a planted counter-case further down.
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { parseReviewHeader } from './intent-check-lib.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (rel) => readFileSync(join(ROOT, rel), 'utf8');
const template = (name) => read(`intents/_templates/${name}.md`);
const skill = (name) => read(`.claude/skills/${name}/SKILL.md`);

/** The `## ` headings of a template, outside code fences and HTML comments. */
export function templateHeadings(text) {
  const out = [];
  let fence = false;
  let comment = false;
  for (const line of text.split(/\r?\n/)) {
    if (/^```/.test(line)) fence = !fence;
    if (!fence && !comment && /^## /.test(line)) out.push(line.slice(3).trim());
    if (!fence) {
      const opens = (line.match(/<!--/g) ?? []).length;
      const closes = (line.match(/-->/g) ?? []).length;
      if (opens > closes) comment = true;
      else if (closes > opens || (closes && !opens)) comment = false;
    }
  }
  return out;
}

/** The headings a skill names, backticked as `## X`, in its `## 4.` step. */
export function skillHeadings(text) {
  const m = /^## 4\..*$([\s\S]*?)(?=^## \d|(?![\s\S]))/m.exec(text);
  return [...(m?.[1] ?? '').matchAll(/`## ([^`]+)`/g)].map((x) => x[1].trim());
}

/** What is in one list and not the other, both ways. */
export const disagreement = (a, b) => ({
  onlyTemplate: a.filter((h) => !b.includes(h)),
  onlySkill: b.filter((h) => !a.includes(h)),
});

const SPEC = ['Decisions', 'Sources that apply', 'Behaviour', 'Interpretations', 'Acceptance criteria', 'Non-functional', 'Out of scope', 'Assumptions I made'];

describe('the heading helpers', () => {
  it('skip fences and comments, and read only the skill step 4', () => {
    const t = '# T\n## A\n<!-- x\n## Hidden\n-->\n```\n## Fenced\n```\n## B\n';
    expect(templateHeadings(t)).toEqual(['A', 'B']);
    const s = '## 3. Q\n`## Other`\n## 4. Write `x.md`\n- `## A`\n- `## B`\n## 5. Validate\n`## Later`\n';
    expect(skillHeadings(s)).toEqual(['A', 'B']);
  });

  it('report a planted mismatch on either side', () => {
    expect(disagreement(['A', 'B'], ['A', 'B', 'C'])).toEqual({ onlyTemplate: [], onlySkill: ['C'] });
    expect(disagreement(['A', 'B', 'C'], ['A', 'B'])).toEqual({ onlyTemplate: ['C'], onlySkill: [] });
  });
});

describe('the spec template and /spec', () => {
  const t = template('spec');
  it('has the B6 headings in order, and the skill names the same', () => {
    expect(templateHeadings(t)).toEqual(SPEC);
    expect(disagreement(templateHeadings(t), skillHeadings(skill('spec')))).toEqual({ onlyTemplate: [], onlySkill: [] });
  });

  it('opens with ## Decisions holding the three parts in order', () => {
    const at = (s) => t.indexOf(s);
    expect(at('## Decisions')).toBeGreaterThan(0);
    expect(at('### Open questions')).toBeGreaterThan(at('## Decisions'));
    expect(at('### Weak points')).toBeGreaterThan(at('### Open questions'));
    expect(at('### Answers and amendments')).toBeGreaterThan(at('### Weak points'));
    expect(at('## Sources that apply')).toBeGreaterThan(at('### Answers and amendments'));
    expect(t).toMatch(/Recommend a:/);
    expect(t).toContain('Nothing open: accept or say what to change.');
    expect(t).toContain('then `spec_accepted`.');
  });

  it('has two keep-one blocks and the five tooling bullets', () => {
    expect(t.match(/<!-- Keep one: product \| kit tooling -->/g)).toHaveLength(2);
    for (const name of ['Git safety', 'Records others read', 'Size and lint', 'Same words in several files', 'Skill versions']) {
      expect(t).toContain(`**${name}:**`);
    }
    expect(t).toContain('Aim for 250 lines or fewer');
  });
});

const PLAN = ['Decisions', 'Goal', 'Risks', 'Verified against the codebase', 'Where this goes', 'Subtasks', 'Tests', 'Validation', 'Assumptions I made', 'Progress'];

describe('the plan template and /build-plan', () => {
  const t = template('plan');
  it('has the B9 headings in order, and the skill names the same', () => {
    expect(templateHeadings(t)).toEqual(PLAN);
    expect(disagreement(templateHeadings(t), skillHeadings(skill('build-plan')))).toEqual({ onlyTemplate: [], onlySkill: [] });
  });

  it('opens with Decisions: Gaps, Weak points, Answers and amendments', () => {
    const at = (s) => t.indexOf(s);
    expect(at('### Gaps')).toBeGreaterThan(at('## Decisions'));
    expect(at('### Weak points')).toBeGreaterThan(at('### Gaps'));
    expect(at('### Answers and amendments')).toBeGreaterThan(at('### Weak points'));
    expect(at('## Goal')).toBeGreaterThan(at('### Answers and amendments'));
  });

  it('tags Verified entries by subtask, starts subtasks with 0, and has a Live check line', () => {
    expect(t).toMatch(/- `path:line` — .* \(S<n>\)/);
    expect(t).toMatch(/^0\. \*\*Re-read\.\*\*/m);
    expect(t).toMatch(/^- Live check: .*owed \(rule <1\|2\|3>\)/m);
    expect(t).toContain('Aim for 350 lines or fewer, Verified included.');
  });

  it('says "Manual browser check" in no template', () => {
    const dir = join(ROOT, 'intents/_templates');
    const files = readdirSync(dir);
    for (const f of ['intent.md', 'spec.md', 'plan.md', 'review.md', 'metadata.yml']) expect(files).toContain(f);
    for (const f of files) expect(readFileSync(join(dir, f), 'utf8'), f).not.toContain('Manual browser check');
  });
});

describe('the intent template and /intent', () => {
  const t = template('intent');
  it('keeps its headings, and the skill names the same', () => {
    expect(templateHeadings(t)).toEqual(['Problem', 'Outcome', 'Constraints', 'Type-specific questions', 'Assumptions I made']);
    expect(disagreement(templateHeadings(t), skillHeadings(skill('intent')))).toEqual({ onlyTemplate: [], onlySkill: [] });
  });
  it('asks the tooling prompts', () => {
    expect(t).toContain('`blocked_by:`');
    expect(t).toContain('kit tooling');
    expect(t).toContain('Aim for 80 lines or fewer');
  });
});

const REVIEW = ['Findings', 'The change', 'Read before approving', 'Live check', 'Not checked', 'Earlier rounds', 'Passes', 'Type check', 'Mutants', 'Verified myself vs. taken on trust'];
// `## KonMari check` is appended by /konmari after the last of these: never in the
// template, never in /review's step 4 list; if a template shows it, it is last.
const KONMARI = 'KonMari check';
export const withoutTrailingKonMari = (hs) => (hs.at(-1) === KONMARI ? hs.slice(0, -1) : hs);
const NINE = ['verdict', 'tier', 'reviewed-commit', 'round', 'sampled', 'run', 'live-check', 'diff-read', 'sample-result'];

describe('the review template, the policy and /review', () => {
  const t = template('review');
  const lines = t.split(/\r?\n/);

  it('has the B15 headings in order, and /review names the same', () => {
    expect(withoutTrailingKonMari(templateHeadings(t))).toEqual(REVIEW);
    const named = [...new Set(skillHeadings(skill('review')))]; // first mention of each, in order
    expect(withoutTrailingKonMari(named)).toEqual(REVIEW);
    expect(disagreement(templateHeadings(t), named.filter((h) => h !== KONMARI))).toEqual({ onlyTemplate: [], onlySkill: [] });
  });

  it('puts the KonMari heading last or nowhere, and says /review never writes it', () => {
    expect(templateHeadings(t)).not.toContain(KONMARI); // a comment only, no empty heading
    expect(t).toMatch(/`## KonMari check` comes last, after this section/);
    expect(t).toMatch(/\/review never writes this heading/);
    expect(skill('review').replace(/\s+/g, ' ')).toMatch(/`## KonMari check` comes after that last one, appended by `\/konmari`; `\/review` never writes that heading/);
    expect(read('REVIEW-POLICY.md').replace(/\s+/g, ' ')).toMatch(/last the KonMari check, which `\/konmari` appends and `\/review` never writes/);
    // the planted cases: before Verified fails, last passes
    const before = [...REVIEW.slice(0, -1), KONMARI, REVIEW.at(-1)];
    expect(withoutTrailingKonMari(before)).not.toEqual(REVIEW);
    expect(withoutTrailingKonMari([...REVIEW, KONMARI])).toEqual(REVIEW);
  });

  it('has exactly the nine header keys, and nothing else before the first ## reads as a field', () => {
    expect(Object.keys(parseReviewHeader(t))).toEqual(NINE);
    let comment = false;
    for (const line of lines.slice(0, lines.findIndex((l) => /^## /.test(l)))) {
      const inComment = comment || line.startsWith('<!--');
      if (line.includes('<!--') && !line.includes('-->')) comment = true;
      if (line.includes('-->')) comment = false;
      if (inComment || line === '' || line.startsWith('# ') || line.startsWith('**')) continue;
      expect(line, 'a line before the first ##').toMatch(/^(verdict|tier|reviewed-commit|round|sampled|run|live-check|diff-read|sample-result): /);
    }
    expect(lines.filter((l) => /^\*\*(What changed|Verdict|You)\.\*\*/.test(l))).toHaveLength(3);
  });

  it('puts a blank line before ---, findings before it and passes after it', () => {
    const dash = lines.indexOf('---');
    expect(dash).toBeGreaterThan(0);
    expect(lines[dash - 1]).toBe('');
    expect(t.indexOf('## Findings')).toBeLessThan(t.indexOf('\n---'));
    expect(t.indexOf('## Passes')).toBeGreaterThan(t.indexOf('\n---'));
    expect(t).toContain('Aim for 200 lines or fewer');
  });

  it('has a verdict-words row per verdict and the diff-read: needed case', () => {
    for (const row of ['| attest |', '| escalate, diff-read: not-needed |', '| escalate, diff-read: needed |', '| rework |']) {
      expect(t, row).toContain(row);
    }
  });

  it('is the one copy: the policy points to it and no longer holds the example', () => {
    const policy = read('REVIEW-POLICY.md');
    expect(policy).toContain('intents/_templates/review.md');
    expect(policy).not.toContain('verdict: attest | escalate | rework');
  });

  it('puts review-history.md in rule 1, /live-check, intents/README.md and /auto', () => {
    expect(read('REVIEW-POLICY.md')).toContain('`review-history.md`');
    expect(skill('live-check')).toContain('`review-history.md`');
    expect(read('intents/README.md')).toMatch(/review-history\.md .*earlier review rounds/);
    expect(read('intents/README.md')).toContain('writes `review.md` and `review-history.md`');
    expect(skill('auto')).toContain('`review-history.md`');
    expect(skill('review')).toContain('`review-history.md`');
  });

  it('has /auto name the place of each answer', () => {
    const auto = skill('auto').replace(/\s+/g, ' ');
    for (const place of ['`spec.md` → `## Decisions`', '`plan.md` → `## Decisions`', '`review.md` → `## Findings`']) {
      expect(auto, place).toContain(place);
    }
  });

  it('bumps the four drafting and review skills\' stamps to the version in their metadata', () => {
    const versions = { spec: '0.5.0', 'build-plan': '0.5.0', review: '0.5.0' };
    for (const [name, v] of Object.entries(versions)) {
      const s = skill(name);
      expect(s).toContain(`  version: ${v}`);
      expect(s).toContain(`mediathek-assistant/${name}@${v}`);
    }
    const intent = skill('intent');
    const meta = /version: (\S+)/.exec(intent)[1];
    expect(intent).toContain(`mediathek-assistant/intent@${meta}`);
  });
});
