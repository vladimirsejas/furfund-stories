(() => {
  // show only the fields that belong to the chosen type; hidden ones are not sent
  const kind = document.getElementById("registration-kind");
  function applyKind() {
    document.querySelectorAll("[data-kind-only]").forEach(box => {
      const show = !kind || !kind.value || box.dataset.kindOnly === kind.value;
      box.hidden = !show;
      box.querySelectorAll("input,textarea").forEach(field => { field.disabled = !show; });
    });
  }
  if (kind) { kind.addEventListener("change", applyKind); applyKind(); }
  const dataNode = document.getElementById("register-data");
  const select = document.getElementById("country-code");
  if (!dataNode || !select) return;
  const data = JSON.parse(dataNode.textContent);
  const rules = data.rules;
  const name = document.getElementById("registry-name");
  const url = document.getElementById("registry-url");
  const guidance = document.getElementById("country-guidance");
  const ruleFor = code => rules.find(item => item.code === code) || rules.find(item => item.code === "XX");
  // what was last suggested: only an empty field, or one still holding the suggestion, may be rewritten
  let suggestedName = ruleFor(select.value).registry_label || "";
  let suggestedUrl = ruleFor(select.value).registry_url || "";
  function update() {
    const rule = ruleFor(select.value);
    guidance.replaceChildren();
    const label = document.createElement("p");
    label.textContent = rule.registry_label || data.generic;
    guidance.append(label);
    if (rule.example) { const example = document.createElement("p"); example.textContent = data.example + ": " + rule.example; guidance.append(example); }
    if (rule.registry_url && /^https:\/\//i.test(rule.registry_url.trim())) {
      const link = document.createElement("a");
      link.href = rule.registry_url.trim(); link.textContent = rule.registry_url; link.target = "_blank"; link.rel = "noopener noreferrer";
      guidance.append(link);
    } else if (rule.registry_url) {
      const plain = document.createElement("p"); plain.textContent = rule.registry_url; guidance.append(plain);
    }
    const hint = document.getElementById("payment-examples");
    if (hint) hint.textContent = (rule.payment_examples && rule.payment_examples.length) ? data.payment_prefix + " " + rule.payment_examples.join(", ") : "";
    if (!name.value || name.value === suggestedName) name.value = rule.registry_label || "";
    if (!url.value || url.value === suggestedUrl) url.value = rule.registry_url || "";
    suggestedName = rule.registry_label || "";
    suggestedUrl = rule.registry_url || "";
  }
  select.addEventListener("change", update);
  update();
})();
