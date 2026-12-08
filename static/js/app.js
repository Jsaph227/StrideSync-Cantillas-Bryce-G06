// StrideSync front-end helpers.
(function () {
  document.addEventListener('submit', function (event) {
    var form = event.target;

    // 1. Ask for confirmation on forms marked with data-confirm="...".
    var message = form.getAttribute('data-confirm');
    if (message && !window.confirm(message)) {
      event.preventDefault();
      return;
    }

    // 2. Prevent double submissions: disable the submit buttons once a POST form is sent.
    if ((form.method || '').toLowerCase() === 'post') {
      if (form.dataset.submitted) {
        event.preventDefault();
        return;
      }
      form.dataset.submitted = 'true';
      form.querySelectorAll('button[type="submit"], button:not([type])').forEach(function (button) {
        button.disabled = true;
        button.classList.add('is-busy');
      });
    }
  });

  // Re-enable buttons if the user comes back with the Back button (page restored from cache).
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('form[data-submitted]').forEach(function (form) {
      delete form.dataset.submitted;
      form.querySelectorAll('button').forEach(function (b) { b.disabled = false; b.classList.remove('is-busy'); });
    });
  });
})();
