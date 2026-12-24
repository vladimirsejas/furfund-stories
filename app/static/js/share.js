(() => {
  const dataNode = document.getElementById("share-data");
  const button = document.getElementById("share-button");
  if (!dataNode || !button) return;
  const messages = JSON.parse(dataNode.textContent);
  const feedback = document.getElementById("share-feedback");
  button.addEventListener("click", async () => {
    // the panel shares the organization's public page, not itself
    const data = { title: messages.title || document.title, text: messages.text, url: messages.url || window.location.href };
    try {
      if (navigator.share) { await navigator.share(data); }
      else if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(data.url); feedback.textContent = messages.copied; }
      else { window.prompt(messages.prompt, data.url); }
    } catch (error) { if (error.name !== "AbortError") feedback.textContent = messages.failed; }
  });
})();
