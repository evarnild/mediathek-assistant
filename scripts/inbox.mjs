#!/usr/bin/env node
// `npm run inbox [-- --json]`
//
// Every intent that waits on a maintainer, ranked, with the words that
// move it. Generated from the queue's metadata and, for a live-check stop, the
// evidence page named in that intent's review.md; nothing is stored. The
// ranking and the text are inbox-lib.mjs, which `npm run sessions` reads
// as well.
import { formatInbox } from './inbox-lib.mjs';
import { loadInbox } from './inbox-io.mjs';
import { mainCheckout } from './session-io.mjs';

const root = mainCheckout(process.cwd());
const items = loadInbox(root);
if (process.argv.includes('--json')) console.log(JSON.stringify(items, null, 2));
else console.log(formatInbox(items));
