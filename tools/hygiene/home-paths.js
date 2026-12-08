// Compare matching tracked lines so contributors can clean historical paths incrementally.
'use strict';
const { spawnSync } = require('node:child_process');

// Git selects candidate lines. The second check distinguishes local homes from
// URLs, placeholders in docs, environment variables and escaped JSON slashes.
const candidates = String.raw`[[:alpha:]]:[/\\]+[Uu][Ss][Ee][Rr][Ss][/\\]+|/(home|Users)/`;
const localHome = /(?:[a-z]:[\\/]+users[\\/]+|(?:^|[\s"'(<`=:\[]|file:\/\/)\/(?:home|Users)\/)[\p{L}\p{N}_]/iu;

function matchingLines(root, revision) {
  const args = ['grep', '--no-color', '--no-line-number', '--no-column', '--no-heading',
    '--full-name', '-IHzE', '-e', candidates];
  if (revision) args.push(revision);
  args.push('--');
  const result = spawnSync('git', args, { cwd: root, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  if (result.error || result.stderr || (result.status !== 0 && result.status !== 1)) {
    throw new Error('Cannot scan tracked text for local home paths');
  }
  const lines = new Map();
  const output = result.stdout;
  let start = 0;
  while (start < output.length) {
    const nul = output.indexOf('\0', start);
    const end = output.indexOf('\n', nul + 1);
    if (nul < 0 || end < 0) throw new Error('Invalid git grep record');
    const file = output.slice(start + (revision ? revision.length + 1 : 0), nul);
    const line = output.slice(nul + 1, end).replace(/\r$/, '');
    start = end + 1;
    if (!localHome.test(line)) continue;
    if (!lines.has(file)) lines.set(file, new Map());
    const counts = lines.get(file);
    counts.set(line, (counts.get(line) || 0) + 1);
  }
  return lines;
}

function homePathErrors(root, base = 'HEAD') {
  if (!/^(?:HEAD(?:\^)?|[a-f\d]{40})$/.test(base)) throw new Error('Invalid home path comparison revision');
  const old = matchingLines(root, base);
  const errors = [];
  for (const [file, lines] of matchingLines(root)) {
    const previous = old.get(file);
    const distributed = file.startsWith('src/fidetype/') || file.startsWith('sdk/');
    if (distributed || [...lines].some(([line, count]) => count > (previous?.get(line) || 0))) {
      errors.push(file + ': replace the local home path with a runtime setting or documentation placeholder');
    }
  }
  return errors;
}

module.exports = { homePathErrors };
