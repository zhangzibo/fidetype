// Site script for every generated page: colour theme button, copy buttons, reveal on scroll.
// It makes no network request. Loaded in <head>, so the stored theme applies before the first paint.
(function(){
  var root=document.documentElement;
  root.classList.remove('no-js');
  // Theme: auto -> dark -> light -> auto. Stored per viewer only (localStorage, may be blocked).
  var KEY='fidetype-theme';
  function get(){try{return localStorage.getItem(KEY)}catch(e){return null}}
  function set(v){try{v?localStorage.setItem(KEY,v):localStorage.removeItem(KEY)}catch(e){}}
  function label(v){var b=document.getElementById('theme-btn');if(b)b.setAttribute('aria-label','Colour theme: '+(v||'auto')+'. Select to change.')}
  function apply(v){if(v)root.setAttribute('data-theme',v);else root.removeAttribute('data-theme');label(v)}
  apply(get());
  function fallback(t){var a=document.createElement('textarea');a.value=t;a.style.position='fixed';a.style.opacity='0';document.body.appendChild(a);a.select();try{document.execCommand('copy')}catch(e){}a.remove()}
  document.addEventListener('click',function(e){
    var b=e.target.closest('#theme-btn');
    if(b){var cur=get();var nx=cur==null?'dark':cur==='dark'?'light':null;set(nx);apply(nx)}
    var c=e.target.closest('.copy');
    if(c){var pre=document.getElementById(c.getAttribute('data-for'));var t=pre?pre.getAttribute('data-copy')||pre.innerText:'';
      var done=function(){var o=c.textContent;c.textContent='Copied';setTimeout(function(){c.textContent=o},1400)};
      if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(t).then(done,function(){fallback(t);done()});else{fallback(t);done()}}
  });
  document.addEventListener('DOMContentLoaded',function(){
    label(get());
    const input = document.getElementById('site-query');
    if (input) {
      const list = document.getElementById('site-results');
      const status = document.getElementById('site-status');
      const entries = JSON.parse(document.getElementById('site-index').textContent)
        .map(([title, page, url, body]) => ({
          title, page, url, body, heading: title.toLowerCase(),
          content: (title + ' ' + page + ' ' + body).toLowerCase()
        }));
      let previousQuery = '';
      let previousMatches = entries;
      function update() {
        const query = input.value.trim().toLowerCase();
        list.replaceChildren();
        if (!query) {
          previousQuery = '';
          previousMatches = entries;
          status.textContent = 'Enter a topic or rule ID to find a page.';
          return;
        }
        const terms = query.split(/\s+/);
        // Extending the query can only narrow the set. Keep all matches in
        // index order, independent of the sorted, capped display list.
        const candidates = query.startsWith(previousQuery) ? previousMatches : entries;
        previousMatches = candidates.filter(entry => terms.every(term => entry.content.includes(term)));
        previousQuery = query;
        const matches = previousMatches.slice();
        const rank = entry => entry.heading === query ? 0 : entry.heading.includes(query) ? 1 :
          terms.every(term => entry.heading.includes(term)) ? 2 : 3;
        matches.sort((a, b) => rank(a) - rank(b));
        status.textContent = matches.length > 40 ? 'Showing the first 40 of ' + matches.length + ' results.' :
          matches.length ? matches.length + (matches.length === 1 ? ' result.' : ' results.') :
          'No results. Try a different topic or rule ID.';
        for (const entry of matches.slice(0, 40)) {
          const item = document.createElement('li');
          const link = document.createElement('a');
          link.href = entry.url;
          link.textContent = entry.page ? entry.title + ' · ' + entry.page : entry.title;
          item.append(link);
          if (entry.body) {
            const excerpt = document.createElement('p');
            excerpt.textContent = entry.body.length > 160 ? entry.body.slice(0, 157) + '…' : entry.body;
            item.append(excerpt);
          }
          list.append(item);
        }
      }
      input.addEventListener('input', update);
      input.addEventListener('keydown', event => {
        if (event.key === 'Enter' && list.firstElementChild) {
          event.preventDefault();
          list.querySelector('a').focus();
        }
      });
      update();
    }
    var els=document.querySelectorAll('.reveal');
    if('IntersectionObserver' in window){var io=new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting){x.target.classList.add('in');io.unobserve(x.target)}})},{rootMargin:'0px 0px -8% 0px'});
      els.forEach(function(el){io.observe(el)})}else els.forEach(function(el){el.classList.add('in')});
  });
})();
