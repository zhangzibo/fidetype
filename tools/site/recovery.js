'use strict';

const fs = require('node:fs');
const path = require('node:path');
const md = require('./md');

function document(title, body, refresh = '') {
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title} | Fidetype</title>${refresh}</head><body><main>
${body}
</main></body></html>\n`;
}

function redirect(title, target) {
  return document(title, `<h1>${title}</h1><p><a href="${target}">Open ${title}</a></p>`,
    `<meta http-equiv="refresh" content="0; url=${target}">`);
}

// Called after build.js renders the versioned spec into the fresh output tree.
function writeRecovery(out, { specSource, ruleMap, projectPath }) {
  const version = /^spec\/(nts-1\.0-rc[1-9][0-9]*)\.md$/.exec(specSource);
  if (!version || ruleMap.schema !== 'fidetype.conformance.rule-map/1' ||
      ruleMap.source !== specSource + ' Appendix C.1') {
    throw new Error('Expected the generated rule map for the current NTS specification');
  }
  if (typeof projectPath !== 'string' || !/^\/(?:[A-Za-z0-9_-]+\/)*$/.test(projectPath)) {
    throw new Error('Expected a same-origin project directory');
  }
  const ids = Object.keys(ruleMap.rules);
  if (!ids.length || !ids.every(id => /^[A-Z]+-[A-Z]*[0-9]+$/.test(id))) {
    throw new Error('Invalid rule index');
  }

  const specFile = version[1] + '.html';
  const specPath = path.join(out, 'spec', specFile);
  const html = fs.readFileSync(specPath, 'utf8');
  const found = new Set();
  const indexed = new Set(ids);
  // md.render emits strong markers at definitions, including two rules in one
  // list item. Section 1.3 also illustrates the notation with "for example [FRM-4]".
  const anchored = html.replace(/(for example )?<strong>\[([A-Z]+-[A-Z]*[0-9]+)\]<\/strong>/g,
    (marker, example, id) => {
      if (example) return marker;
      if (!indexed.has(id)) throw new Error('Specification rule missing from index: ' + id);
      if (found.has(id) || html.includes(`id="${id}"`)) throw new Error('Ambiguous rule anchor: ' + id);
      found.add(id);
      return `<strong id="${id}">[${id}]</strong>`;
    });
  if (found.size !== ids.length) throw new Error('Indexed rule missing from the rendered specification');

  // spec/README.md identifies 0.1 as the current release. The rule map follows the RC.
  const release = md.render(fs.readFileSync(path.join(__dirname, '../../spec/neuraltextstream-v0.1.md'), 'utf8'), {
    link(href) {
      if (href.startsWith('#') || /^https?:\/\//i.test(href)) return href;
      const view = href.endsWith('/') ? 'tree' : 'blob';
      return new URL(href, `https://github.com/zhangzibo/fidetype/${view}/main/spec/`).href;
    },
  });

  function write(name, content) {
    const dest = path.join(out, name);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, content);
  }
  fs.writeFileSync(specPath, anchored);
  write('spec/0.1/index.html', document(release.title, release.html));
  write('spec/latest/index.html', redirect('Current NTS specification', '../0.1/'));
  for (const id of ids) {
    write('spec/rule/' + id + '/index.html', redirect('NTS rule ' + id, '../../' + specFile + '#' + id));
  }
  // Pages serves 404.html at the missing URL, which can be arbitrarily deep.
  write('404.html', document('Page not found',
    `<h1>Page not found</h1><p><a href="${projectPath}index.html">Fidetype home</a></p>
<p><a href="${projectPath}spec/latest/">Current NTS specification</a></p>`));
}

module.exports = { writeRecovery };
