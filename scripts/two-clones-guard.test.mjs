// The temp-dir guard of the two-clone helper: a sandbox git or
// script refuses any cwd outside the OS temp dir, so a stray or undefined cwd can
// never reach this repository. The refusals happen before anything runs.
import { tmpdir } from 'node:os';
import { join, parse } from 'node:path';
import { describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { git, gitWith, inTemp, run } from './test-support/two-clones.mjs';

// The drive root, not process.cwd(): a project may itself be checked out under the temp dir.
const OUTSIDE = parse(tmpdir()).root;

describe('the sandbox temp-dir guard', () => {
  it('git, gitWith and run refuse an undefined cwd and a folder outside the temp dir', () => {
    expect(() => git(undefined, 'status')).toThrow(/outside the temp dir/);
    expect(() => gitWith(OUTSIDE, {}, 'status')).toThrow(/outside the temp dir/);
    expect(() => run(undefined, 'whoami.mjs')).toThrow(/outside the temp dir/);
    expect(() => run(OUTSIDE, 'whoami.mjs')).toThrow(/outside the temp dir/);
  });

  it('inTemp accepts the temp dir and what is inside it, not a sibling folder or a parent', () => {
    expect(inTemp(tmpdir())).toBe(true);
    expect(inTemp(join(tmpdir(), 'h112-x', 'a'))).toBe(true);
    expect(inTemp(`${tmpdir()}2`)).toBe(false);
    expect(inTemp(join(`${tmpdir()}2`, 'x'))).toBe(false);
    expect(inTemp(join(tmpdir(), '..'))).toBe(false);
    expect(inTemp(undefined)).toBe(false);
  });
});
