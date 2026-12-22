// The intent's live-check evidence folders, beside the worktrees and never
// inside the repo: `<parent of the repo>/mediathek-assistant-wt/live-checks/<id>-r<n>` and the coordinator's `<id>-r<n>-coord`.
// The choice of names is deliver-lib.mjs's liveCheckFolders; this is the I/O.
import { readdirSync, rmSync } from 'node:fs';
import { dirname } from 'node:path';
import { liveCheckFolders } from './deliver-lib.mjs';
import { worktreePathFor } from './session-lib.mjs';

/** [parent, names]: the intent's evidence directories. A missing or non-folder live-checks/ gives none; plain files are never picked. */
export function evidenceFolders(root, id) {
  const parent = `${dirname(worktreePathFor(root, id, 'x'))}/live-checks`;
  let dirs = [];
  try {
    dirs = readdirSync(parent, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);
  } catch {
    // no live-checks/ (or it is a file): nothing to delete
  }
  return [parent, liveCheckFolders(id, dirs)];
}

/** Deletes them one by one; a folder that resists is left for the owner. */
export function removeEvidence(root, id) {
  const [parent, names] = evidenceFolders(root, id);
  const stuck = names.filter((n) => {
    try {
      return void rmSync(`${parent}/${n}`, { recursive: true });
    } catch {
      return true;
    }
  });
  const gone = names.filter((n) => !stuck.includes(n));
  const left = stuck.length ? `delete ${stuck.map((n) => `${parent}/${n}`).join(', ')} by hand` : null;
  return { text: gone.length ? `deleted live-check evidence ${gone.join(', ')}` : null, left };
}
