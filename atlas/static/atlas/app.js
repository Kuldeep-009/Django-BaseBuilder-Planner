const viewer = document.querySelector("#photo-viewer");
document.querySelectorAll("[data-photo]").forEach(link => {
  link.addEventListener("click", event => {
    if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || !viewer?.showModal) return;
    event.preventDefault();
    const image = viewer.querySelector("img");
    image.src = link.href;
    image.alt = link.querySelector("img").alt;
    viewer.querySelector("p").textContent = [image.alt, link.dataset.credit].filter(Boolean).join(" · ");
    viewer.showModal();
  });
});

const compare = document.querySelector("[data-compare]");
if (compare) {
  const choices = Array.from(compare.querySelectorAll("input[type=checkbox]"));
  const status = compare.querySelector("[data-compare-count]");
  function updateChoices() {
    const count = choices.filter(choice => choice.checked).length;
    status.textContent = `${count} of 3 selected`;
    choices.forEach(choice => {
      choice.disabled = !choice.checked && count >= 3;
    });
  }
  compare.addEventListener("change", updateChoices);
  updateChoices();
}

const preset = document.querySelector("[data-preset]");
if (preset) {
  const presets = JSON.parse(document.querySelector("#priority-presets").textContent);
  const inputs = Array.from(document.querySelectorAll("[data-priority]"));
  function showCurrentPreset() {
    preset.value = Object.keys(presets).find(name =>
      inputs.every(input => input.value === String(presets[name][input.dataset.priority]))
    ) || "";
  }
  preset.hidden = false;
  showCurrentPreset();
  preset.addEventListener("change", () => {
    const weights = presets[preset.value];
    if (weights) inputs.forEach(input => { input.value = weights[input.dataset.priority]; });
  });
  inputs.forEach(input => input.addEventListener("input", showCurrentPreset));
}

const checklist = document.querySelector("[data-checklist]");
if (checklist) {
  const checkboxes = Array.from(checklist.querySelectorAll("input[type=checkbox]"));
  checklist.addEventListener("change", () => {
    const count = checkboxes.filter(box => box.checked).length;
    checklist.querySelector("progress").value = count;
    checklist.querySelector("[data-progress-label]").textContent = `${count} / ${checkboxes.length} complete`;
  });
}

const copy = document.querySelector("[data-copy]");
if (copy && navigator.clipboard?.writeText) {
  copy.hidden = false;
  copy.addEventListener("click", async () => {
    const status = document.querySelector("[data-copy-status]");
    try {
      const response = await fetch(copy.dataset.copy);
      if (!response.ok || !response.headers.get("Content-Type")?.startsWith("text/plain")) {
        throw new Error("Plan unavailable");
      }
      await navigator.clipboard.writeText(await response.text());
      status.textContent = "Saved plan copied.";
    } catch {
      status.textContent = "Copy unavailable. You can download the plan.";
    }
  });
}
