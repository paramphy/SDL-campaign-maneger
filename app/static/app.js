document.addEventListener("DOMContentLoaded", () => {
  const elements = [...document.querySelectorAll('input[name="elements"]')];
  const count = document.getElementById("selected-count");
  const search = document.getElementById("element-search");
  const clear = document.getElementById("clear-elements");
  const chips = document.getElementById("selected-elements");
  const cells = [...document.querySelectorAll(".element-cell[data-search]")];
  const filters = [...document.querySelectorAll(".category-filter")];
  const stoichContainer = document.getElementById("stoichiometry-fields");
  const processContainer = document.getElementById("process-parameter-fields");
  let activeCategory = "all";
  const parseData = (el, attr) => { try { return JSON.parse(el?.dataset?.[attr] || "{}"); } catch (_) { return {}; } };
  const savedParams = parseData(stoichContainer, "params");

  function parameterCard(key, label, saved = {}) {
    const col = document.createElement("div"); col.className = "col-12 col-xl-6";
    const card = document.createElement("div"); card.className = "border rounded p-3 h-100";
    const title = document.createElement("div"); title.className = "fw-semibold mb-2"; title.textContent = label;
    const mode = document.createElement("select"); mode.className = "form-select form-select-sm mb-2";
    mode.name = `vary_${key}`;
    mode.innerHTML = '<option value="vary">Vary between lower and upper limits</option><option value="fixed">Keep constant</option>';
    mode.value = saved.vary === false ? "fixed" : "vary";
    const fields = document.createElement("div"); fields.className = "row g-2";
    const low = document.createElement("input"); low.className = "form-control form-control-sm"; low.type = "number"; low.step = "any"; low.min = "0.000000001"; low.name = `${key}_lower`; low.placeholder = "Lower limit"; low.value = saved.lower ?? "";
    const high = document.createElement("input"); high.className = "form-control form-control-sm"; high.type = "number"; high.step = "any"; high.min = "0.000000001"; high.name = `${key}_upper`; high.placeholder = "Upper limit"; high.value = saved.upper ?? "";
    const fixed = document.createElement("input"); fixed.className = "form-control form-control-sm"; fixed.type = "number"; fixed.step = "any"; fixed.min = "0.000000001"; fixed.name = `${key}_value`; fixed.placeholder = "Fixed value"; fixed.value = saved.value ?? "";
    const a = document.createElement("div"); a.className = "col-6"; a.append(low);
    const b = document.createElement("div"); b.className = "col-6"; b.append(high);
    const c = document.createElement("div"); c.className = "col-12"; c.append(fixed);
    function update() { fields.replaceChildren(); if (mode.value === "vary") fields.append(a,b); else fields.append(c); }
    mode.addEventListener("change", update); update();
    card.append(title, mode, fields); col.append(card); return col;
  }
  function renderStoichiometry() {
    if (!stoichContainer) return;
    const sputtering = document.querySelector('input[name="deposition_enabled"]');
    const section = document.getElementById("sputtering-parameter-section");
    const settings = document.getElementById("deposition-settings");
    const disabled = !!(sputtering && !sputtering.checked);
    if (section) section.hidden = disabled;
    if (settings) {
      settings.hidden = disabled;
      settings.querySelectorAll("input, select, textarea").forEach(el => { el.disabled = disabled; });
    }
    if (disabled) { stoichContainer.replaceChildren(); return; }
    const selected = elements.filter(x => x.checked);
    stoichContainer.replaceChildren();
    selected.forEach(input => stoichContainer.append(parameterCard(`stoichiometry_${input.value}`, `${input.value} stoichiometric coefficient`, savedParams[`stoichiometry_${input.value}`] || {})));
    [["thickness_AD","Deposition thickness (AD)"],["pressure_mTorr","Sputtering pressure (mTorr)"],["rate_%","Deposition rate (%)"]].forEach(([k,l]) => stoichContainer.append(parameterCard(k,l,savedParams[k] || {})));
    if (!selected.length) { const n=document.createElement("div"); n.className="text-secondary small"; n.textContent="Select available target elements above."; stoichContainer.append(n); }
  }
  function renderProcessParameters() {
    if (!processContainer) return;
    const saved = parseData(processContainer,"params"); processContainer.replaceChildren();
    const processing = document.querySelector('input[name="processing_enabled"]');
    const section = document.getElementById("processing-settings");
    const disabled = !!(processing && !processing.checked);
    if (section) {
      section.hidden = disabled;
      section.querySelectorAll("input, select, textarea").forEach(el => { el.disabled = disabled; });
    }
    if (disabled) { processContainer.replaceChildren(); return; }
    [["gas_pressure_hPa","RTP gas pressure (hPa)"],["ramp_C_per_min","RTP ramp rate (°C/min)"],["temperature_c","Processing temperature (°C)"],["duration_min","Processing duration (min)"],["cooling_rate_c_per_min","Cooling rate (°C/min)"],["quench_at_percent","Quench threshold (%)"]].forEach(([k,l]) => processContainer.append(parameterCard(k,l,saved[k] || {})));
  }
  function renderSelected() {
    const selected = elements.filter(x => x.checked);
    if (count) count.textContent = String(selected.length);
    renderStoichiometry();
    if (chips) {
      chips.replaceChildren();
      if (!selected.length) { const e=document.createElement("span"); e.className="selection-empty"; e.textContent="No elements selected yet"; chips.append(e); }
      selected.forEach(input => { const cell=input.closest(".element-cell"); const chip=document.createElement("span"); chip.className="selected-chip"; const label=document.createElement("span"); label.textContent=input.value; const remove=document.createElement("button"); remove.type="button"; remove.textContent="×"; remove.addEventListener("click",()=>{input.checked=false;renderSelected();}); chip.append(label,remove); chips.append(chip); });
    }
  }
  function applyFilters() {
    const q=search?.value.trim().toLowerCase()||"";
    cells.forEach(cell=>{const match=(!q||cell.dataset.search.includes(q))&&(activeCategory==="all"||cell.dataset.category===activeCategory);cell.classList.toggle("is-dimmed",!match);});
  }
  elements.forEach(x=>x.addEventListener("change",renderSelected));
  clear?.addEventListener("click",()=>{elements.forEach(x=>{if(!x.disabled)x.checked=false;});renderSelected();});
  search?.addEventListener("input",applyFilters);
  filters.forEach(b=>b.addEventListener("click",()=>{activeCategory=b.dataset.filter||"all";filters.forEach(x=>x.classList.toggle("active",x===b));applyFilters();}));
  document.querySelector('input[name="processing_enabled"]')?.addEventListener("change",renderProcessParameters);
  document.querySelector('input[name="deposition_enabled"]')?.addEventListener("change",renderSelected);
  const campaignForm = document.getElementById("campaign-form");
  const previewStatus = document.getElementById("naming-preview-status");
  const previewRanking = document.getElementById("naming-preview-ranking");
  const previewNames = document.getElementById("naming-preview-names");
  const previewList = document.getElementById("naming-preview-list");
  const campaignNamePreview = document.getElementById("campaign-name-preview");
  let previewTimer = null;
  async function updateNamingPreview() {
    if (!campaignForm || !previewStatus) return;
    previewStatus.textContent = "Updating preview…";
    try {
      const response = await fetch("/campaigns/preview-naming", { method: "POST", body: new FormData(campaignForm), credentials: "same-origin" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Complete the required campaign fields.");
      campaignNamePreview.value = data.campaign_name;
      previewStatus.textContent = data.number_of_experiments + " experiment(s) · process " + data.process_code + " · created " + data.created_at;
      previewRanking.replaceChildren();
      const heading = document.createElement("div"); heading.className = "fw-semibold"; heading.textContent = "Automatic parameter ranking"; previewRanking.append(heading);
      if (!data.parameter_ranking.length) { const empty = document.createElement("div"); empty.textContent = "No numerical parameter varies; sequence numbers distinguish experiments."; previewRanking.append(empty); }
      else data.parameter_ranking.forEach(item => { const line = document.createElement("div"); line.textContent = item.rank + ". " + item.label + " — " + (item.relative_spread * 100).toFixed(1) + "% relative spread"; previewRanking.append(line); });
      previewList.replaceChildren();
      data.experiment_names.forEach(name => { const item = document.createElement("li"); item.textContent = name; previewList.append(item); });
      previewNames.hidden = false;
    } catch (error) { previewStatus.textContent = error.message; previewRanking.replaceChildren(); previewList.replaceChildren(); previewNames.hidden = true; }
  }
  function scheduleNamingPreview() { if (!campaignForm) return; clearTimeout(previewTimer); previewTimer = setTimeout(updateNamingPreview, 700); }
  campaignForm?.addEventListener("input", scheduleNamingPreview);
  campaignForm?.addEventListener("change", scheduleNamingPreview);
  scheduleNamingPreview();
  renderSelected(); renderProcessParameters(); applyFilters();
});
