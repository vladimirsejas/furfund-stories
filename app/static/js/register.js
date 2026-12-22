(() => {
  const dataNode = document.getElementById("register-data");
  const select = document.getElementById("country-code");
  if (!dataNode || !select) return;
  const data = JSON.parse(dataNode.textContent);
  const rules = data.rules;
  const kind = document.getElementById("registration-kind");
  const registered = document.getElementById("registered-fields");
  const independent = document.getElementById("independent-fields");
  // Each person only sees the questions that apply to them.
  function showKind() {
    const isIndependent = kind.value === "independent";
    registered.hidden = isIndependent;
    independent.hidden = !isIndependent;
  }
  const guidance = document.getElementById("country-guidance");
  function update() {
    const rule = rules.find(item => item.code === select.value) || rules.find(item => item.code === "XX");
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
  }
  select.addEventListener("change", update);
  kind.addEventListener("change", showKind);
  showKind();
  update();
})();
