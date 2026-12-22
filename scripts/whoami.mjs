#!/usr/bin/env node
// `npm run whoami [-- --hash]`: who this clone is, as <handle>@<computer>,
// or what is missing and how to fix it. `--hash` prints the maintainers.yml
// line for this clone (the email is hashed; no address is ever printed).
import { hashLine, whoami } from './maintainers-io.mjs';

if (process.argv.includes('--hash')) {
  const line = hashLine(process.cwd());
  if (!line) {
    console.error('git config user.email is not set.');
    process.exit(1);
  }
  console.log('Add this under "maintainers:" in maintainers.yml (replace <handle>; list every computer this email uses, comma separated):');
  console.log(line);
  console.log('The hash is not secret: a known address can be checked against it, nothing more.');
} else {
  const me = whoami(process.cwd());
  if (!me.ok) {
    console.error(me.error);
    process.exit(1);
  }
  console.log(me.who);
}
