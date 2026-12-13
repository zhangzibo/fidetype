// Build the search data from public pages after rendering, using their actual heading anchors.
const fs = require('node:fs');
const path = require('node:path');

// Match quoted attributes as a unit. In particular, a ">" in a copy
// button's data attribute must not turn the rest of the attribute into prose.
const TAG = /<\/?[a-z][\w:-]*\b(?:[^"'<>]|"[^"]*"|'[^']*')*>/gi;
const VOID = new Set('area base br col embed hr img input link meta param source track wbr'.split(' '));

function publicMarkup(html) {
  const markup = html.replace(/<!--[\s\S]*?-->|<(script|style|textarea)\b(?:[^"'<>]|"[^"]*"|'[^']*')*>[\s\S]*?<\/\1\s*>/gi, ' ');
  const chunks = [];
  const skipped = [];
  let heading = null;
  let start = 0;
  for (const match of markup.matchAll(TAG)) {
    const tag = match[0];
    const name = tag.match(/^<\/?([\w:-]+)/)[1].toLowerCase();
    if (!skipped.length) chunks.push(markup.slice(start, match.index));
    if (tag.startsWith('</')) {
      if (!skipped.length) {
        chunks.push(tag);
        if (name === heading) heading = null;
      }
      else if (name === skipped[skipped.length - 1]) skipped.pop();
    } else {
      const attrs = tag.match(/[^\s=<>/]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?/g) || [];
      const omit = ['pre', 'template', 'button', 'noscript'].includes(name) || (name === 'code' && !heading) ||
        attrs.some(a => /^hidden(?:\s*=|$)|^aria-hidden\s*=\s*["']?true["']?$/i.test(a));
      if (skipped.length || omit) {
        if (!VOID.has(name) && !tag.endsWith('/>')) skipped.push(name);
        chunks.push(' ');
      } else {
        chunks.push(tag);
        // Inline code in an indexed heading is its public name (e.g. submission.json).
        // Continue excluding code examples and attribute values from searchable prose.
        if (/^<h[2-4] id="[^"]+">$/.test(tag)) heading = name;
      }
    }
    start = match.index + tag.length;
  }
  if (!skipped.length) chunks.push(markup.slice(start));
  return chunks.join('');
}

function text(html) {
  return html.replace(TAG, ' ').replace(/&(amp|lt|gt|quot|#39|nbsp);/g,
    (_, key) => ({ amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'", nbsp: ' ' })[key])
    .replace(/\s+/g, ' ').trim();
}

function entries(out, urls) {
  const rows = [];
  for (const url of new Set(urls)) {
    const html = publicMarkup(fs.readFileSync(path.join(out, url), 'utf8'));
    const title = text(html.match(/<title>([\s\S]*?)<\/title>/i)[1]).replace(/ \| Fidetype$/, '');
    const main = html.match(/<main\b[^>]*>([\s\S]*?)<\/main>/i);
    const body = main ? main[1].replace(/<details class="toc">[\s\S]*?<\/details>/g, '') : '';
    const headings = [...body.matchAll(/<h([2-4]) id="([^"]+)">([\s\S]*?)<\/h\1>/g)];
    rows.push([title, '', url, text(body.slice(0, headings[0]?.index))]);
    for (const [i, h] of headings.entries()) {
      const section = body.slice(h.index + h[0].length, headings[i + 1]?.index);
      const label = text(h[3].replace(/^\s*<a\b[^>]*>\s*#\s*<\/a>/i, ''));
      if (label) rows.push([label, title, url + '#' + h[2], text(section)]);
    }
    for (const r of body.matchAll(/<strong id="([A-Z]+-[A-Z]*\d+)">\[\1\]<\/strong>([\s\S]*?)(?=<strong id="|<\/li>|<\/p>)/g)) {
      rows.push([r[1], title, url + '#' + r[1], text(r[2])]);
    }
  }
  return JSON.stringify(rows).replace(/</g, '\\u003c');
}

module.exports = { entries };
