// FAQ Accordion: Close other questions when one is opened
const allQuestions = document.querySelectorAll('details');

allQuestions.forEach(function (item) {
  item.addEventListener('toggle', function () {
    if (item.open) {
      allQuestions.forEach(function (otherItem) {
        if (otherItem !== item) {
          otherItem.open = false;
        }
      });
    }
  });
});

// ---- Loading feedback ----
// Pages, sign-in and saving all wait on Firebase for a moment. While they
// do, a thin bar runs along the top of the page and the button that was
// pressed shows a spinner, so it's clear something is happening.
const LearnSpaceLoading = (function () {
  const bar = document.createElement('div');
  bar.className = 'ls-loading-bar';
  bar.setAttribute('role', 'progressbar');
  bar.setAttribute('aria-label', 'Loading');
  bar.hidden = true;
  document.body.appendChild(bar);

  function start() {
    bar.hidden = false;
    bar.classList.remove('is-active');
    void bar.offsetWidth; // Restart the animation.
    bar.classList.add('is-active');
  }

  function stop() {
    bar.classList.remove('is-active');
    bar.hidden = true;
  }

  // Shows a spinner on a button (with optional text) and disables it.
  function buttonBusy(button, busy, text) {
    if (!button) return;
    if (busy) {
      if (button.dataset.lsIdleHtml === undefined) button.dataset.lsIdleHtml = button.innerHTML;
      button.style.minWidth = button.offsetWidth + 'px';
      const label = text || button.dataset.loadingText || button.textContent.trim();
      button.innerHTML = '<span class="ls-spinner" aria-hidden="true"></span> ';
      button.appendChild(document.createTextNode(label));
      button.disabled = true;
      button.setAttribute('aria-busy', 'true');
    } else if (button.dataset.lsIdleHtml !== undefined) {
      button.innerHTML = button.dataset.lsIdleHtml;
      delete button.dataset.lsIdleHtml;
      button.style.minWidth = '';
      button.disabled = false;
      button.removeAttribute('aria-busy');
    }
  }

  // Following a link to another page of the site.
  document.addEventListener('click', function (event) {
    const link = event.target.closest('a[href]');
    if (!link || event.defaultPrevented || event.button !== 0) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (link.target && link.target !== '_self') return;
    if (link.hasAttribute('download') || link.hasAttribute('data-no-loading')) return;
    const url = new URL(link.href, window.location.href);
    if (url.origin !== window.location.origin) return;
    if (url.pathname === window.location.pathname && url.search === window.location.search && url.hash) return;
    start();
  });

  // Sending a form (enroll, mark complete, save a course, contact, sign out...).
  // Forms whose own script stops the normal send (like sign-in) handle this themselves.
  document.addEventListener('submit', function (event) {
    if (event.defaultPrevented) return;
    const button = event.submitter || event.target.querySelector('[type="submit"]');
    start();
    // Wait a moment so the button's own value is still sent with the form.
    setTimeout(function () { buttonBusy(button, true); }, 0);
  });

  // Coming back with the Back button can show the old page with its spinners.
  window.addEventListener('pageshow', function (event) {
    if (!event.persisted) return;
    stop();
    document.querySelectorAll('[aria-busy="true"]').forEach(function (b) { buttonBusy(b, false); });
  });

  return { start: start, stop: stop, buttonBusy: buttonBusy };
})();
window.LearnSpaceLoading = LearnSpaceLoading;
