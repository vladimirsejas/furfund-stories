(() => {
  // A second click while the first submission is on its way does nothing. Without JavaScript the form just submits.
  document.querySelectorAll("form[data-submit-once]").forEach((form) => {
    let sent = false;
    const button = form.querySelector("button[type=submit]");
    form.addEventListener("submit", (event) => {
      if (sent) { event.preventDefault(); return; }
      sent = true;
      if (button) button.disabled = true;
    });
    // coming back with the Back button must leave the form usable again
    window.addEventListener("pageshow", () => { sent = false; if (button) button.disabled = false; });
  });
})();
