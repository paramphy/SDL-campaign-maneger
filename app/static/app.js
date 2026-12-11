document.addEventListener("DOMContentLoaded", () => {
  const elements = [...document.querySelectorAll('input[name="elements"]')];
  const count = document.getElementById("selected-count");
  const search = document.getElementById("element-search");
  const clear = document.getElementById("clear-elements");
  const chips = document.getElementById("selected-elements");
  const cells = [...document.querySelectorAll(".element-cell[data-search]")];
  const filters = [...document.querySelectorAll(".category-filter")];
  const stoichContainer = document.getElementById("stoichiometry-fields");
  let activeCategory = "all";
  let stoichValues = {};
  if (stoichContainer) {
    try { stoichValues = JSON.parse(stoichContainer.dataset.stoich || "{}"); } catch (_) {}
  }

  function renderStoichiometry(selected) {
    if (!stoichContainer) return;
    const previous = {};
    stoichContainer.querySelectorAll("input[name^='stoichiometry_']").forEach((input) => {
      previous[input.name.replace("stoichiometry_", "")] = input.value;
    });
    stoichContainer.replaceChildren();
    selected.forEach((input) => {
      const symbol = input.value;
      const col = document.createElement("div");
      col.className = "col-6 col-md-3 col-lg-2";
      const label = document.createElement("label");
      label.className = "form-label small";
      label.textContent = `${symbol} coefficient`;
      label.htmlFor = `stoich-${symbol}`;
      const field = document.createElement("input");
      field.className = "form-control form-control-sm";
      field.type = "number";
      field.min = "0";
      field.step = "any";
      field.name = `stoichiometry_${symbol}`;
      field.id = `stoich-${symbol}`;
      field.placeholder = "Optional";
      field.value = previous[symbol] ?? stoichValues[symbol] ?? "";
      col.append(label, field);
      stoichContainer.append(col);
    });
    if (!selected.length) {
      const note = document.createElement("div");
      note.className = "form-text";
      note.textContent = "Select elements above to enter stoichiometric coefficients.";
      stoichContainer.append(note);
    }
  }

  function renderSelected() {
    const selected = elements.filter((input) => input.checked);
    if (count) count.textContent = String(selected.length);
    renderStoichiometry(selected);
    if (!chips) return;
    chips.replaceChildren();
    if (!selected.length) {
      const empty = document.createElement("span");
      empty.className = "selection-empty";
      empty.textContent = "No elements selected yet";
      chips.append(empty);
      return;
    }
    selected.forEach((input) => {
      const cell = input.closest(".element-cell");
      const symbol = input.value;
      const name = cell?.dataset.search?.split(" ").slice(1).join(" ") || symbol;
      const chip = document.createElement("span");
      chip.className = "selected-chip";
      const label = document.createElement("span");
      label.textContent = `${symbol} · ${name.charAt(0).toUpperCase()}${name.slice(1)}`;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.setAttribute("aria-label", `Remove ${symbol}`);
      remove.textContent = "×";
      remove.addEventListener("click", () => {
        input.checked = false;
        renderSelected();
        applyFilters();
      });
      chip.append(label, remove);
      chips.append(chip);
    });
  }

  function applyFilters() {
    const query = search?.value.trim().toLowerCase() || "";
    cells.forEach((cell) => {
      const textMatch = !query || cell.dataset.search.includes(query);
      const categoryMatch = activeCategory === "all" || cell.dataset.category === activeCategory;
      cell.classList.toggle("is-dimmed", !(textMatch && categoryMatch));
      cell.classList.toggle("is-match", Boolean(query) && textMatch && categoryMatch);
    });
  }

  elements.forEach((input) => input.addEventListener("change", renderSelected));
  if (clear) clear.addEventListener("click", () => {
    elements.forEach((input) => { input.checked = false; });
    renderSelected();
  });
  if (search) search.addEventListener("input", applyFilters);
  filters.forEach((button) => button.addEventListener("click", () => {
    activeCategory = button.dataset.filter || "all";
    filters.forEach((item) => item.classList.toggle("active", item === button));
    applyFilters();
  }));

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k" && search) {
      event.preventDefault();
      search.focus();
    }
  });

  renderSelected();
  applyFilters();
});
