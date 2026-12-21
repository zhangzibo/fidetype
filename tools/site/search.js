// Build the search data from public pages after rendering, using their actual heading anchors.
const fs = require('node:fs');
const path = require('node:path');

// Match quoted attributes as a unit. In particular, a ">" in a copy
// button's data attribute must not turn the rest of the attribute into prose.
const TAG = /<\/?[a-z][\w:-]*\b(?:[^"'<>]|"[^"]*"|'[^']*')*>/gi;
const VOID = new Set('area base br col embed hr img input link meta param source track wbr'.split(' '));

function publicMarkup(html) {
  const markup = html.replace(/<!--[\s\S]*?-->|<(script|style|textarea)\b(?:[^"'<>]|"[^"]*"|'[^']*')*>[\s\S]*?<\/\1\s*>/gi, ' ')
    // These exact literals carry rule semantics. Still skip hidden parents and code blocks.
    .replace(/<code>([+-]inf)<\/code>/g, '$1');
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

// Remove parenthetical project references without losing adjacent dates and status notes.
const ITEM = String.raw`(?:roadmap (?:task |item )?|task |outline for )?[PM]\d+-\d+[a-z]?(?:/\d+)*`;
const NOTE = new RegExp(String.raw` ?\( *${ITEM}(?:, ${ITEM})* *\)|, ${ITEM}(?=[;)])`, 'gi');
const NOTE_PREFIX = new RegExp(String.raw`\( *${ITEM} *[,;:] `, 'gi');

// These numbers identify public conformance gaps in NTS Appendix C.2.
function publicGap(url, number) {
  if (url === 'sdk/rust/index.html') return number === '1';
  if (url === 'spec/index.html') return ['2', '3', '4', '12', '13'].includes(number);
  return /^spec\/nts-1\.0-rc\d+\.html$/.test(url) && /^(?:[1-9]|1[0-3])$/.test(number);
}

// Clean the searchable fields only. The original fragment is required for navigation.
function text(html, url) {
  // Keep cells separate until filtering is done. A Gap label and a number in
  // another column are independent values, even when intervening cells are empty.
  const prose = html.replace(TAG, tag => /^<\/?t[dh]\b/i.test(tag) ? '\0' : ' ')
    .replace(/&(amp|lt|gt|quot|#39|nbsp);/g,
      (_, key) => ({ amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'", nbsp: ' ' })[key])
    .replace(/\s+/g, ' ').trim();
  return prose
    .replace(/\badded by roadmap task P\d+-\d+[a-z]?,/gi, 'added')
    .replace(NOTE, '').replace(NOTE_PREFIX, '(')
    .replace(/\bpre-P\d+-\d+[a-z]?\b/gi, 'earlier')
    .replace(/\b(?:roadmap (?:task |item )?|task )?P\d+-\d+[a-z]?\b/gi, 'roadmap item')
    .replace(/\bM\d+-\d+[a-z]?(?:\/\d+)*\b/gi, 'model')
    .replace(/\bD-\d+[a-z]?\b/gi, 'decision')
    .replace(/\bR-\d+[a-z]?\b/gi, 'record')
    .replace(/\bG-(\d+[a-z]?)\b/gi, (id, number) => publicGap(url, number) ? id : 'gap')
    .replace(/\b(gaps?) \d+\b/gi, '$1')
    .replace(/\btcfg-[0-9a-f]{6,}\b/gi, 'calibration run')
    .replace(/[\s\0]+/g, ' ').trim();
}

function entries(out, urls) {
  const rows = [];
  for (const url of new Set(urls)) {
    const html = publicMarkup(fs.readFileSync(path.join(out, url), 'utf8'));
    const title = text(html.match(/<title>([\s\S]*?)<\/title>/i)[1], url).replace(/ \| Fidetype$/, '');
    const main = html.match(/<main\b[^>]*>([\s\S]*?)<\/main>/i);
    const body = main ? main[1].replace(/<details class="toc">[\s\S]*?<\/details>/g, '') : '';
    const headings = [...body.matchAll(/<h([2-4]) id="([^"]+)">([\s\S]*?)<\/h\1>/g)];
    rows.push([title, '', url, text(body.slice(0, headings[0]?.index), url)]);
    for (const [i, h] of headings.entries()) {
      const section = body.slice(h.index + h[0].length, headings[i + 1]?.index);
      const label = text(h[3].replace(/^\s*<a\b[^>]*>\s*#\s*<\/a>/i, ''), url);
      if (label) rows.push([label, title, url + '#' + h[2], text(section, url)]);
    }
    for (const r of body.matchAll(/<strong id="([A-Z]+-[A-Z]*\d+)">\[\1\]<\/strong>([\s\S]*?)(?=<strong id="|<\/li>|<\/p>)/g)) {
      if (text(r[1], url) === r[1]) rows.push([r[1], title, url + '#' + r[1], text(r[2], url)]);
    }
  }
  return JSON.stringify(rows).replace(/</g, '\\u003c');
}

module.exports = { entries };
