(() => {
  document.querySelectorAll("input[data-toggle-password]").forEach((box) => {
    box.addEventListener("change", () => {
      const form = box.closest("form");
      if (!form) return;
      form.querySelectorAll("input[name='password']").forEach((field) => {
        field.type = box.checked ? "text" : "password";
      });
    });
  });
})();
