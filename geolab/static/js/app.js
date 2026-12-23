window.GeoLabApp = (() => {
  const SAMPLE_TYPES = ["SS", "SH", "B", "L", "BL", "N"];
  const state = {
    sid: null,
    sample: null,
    res: null,
    charts: {},
    reportCfg: {},
    orderCatalog: {},
    orders: [],
    activeOrdId: null,
    ordItemsDraft: [],
  };
  const el = (id) => document.getElementById(id);
  const esc = (v) => String(v ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const isDark = () => document.documentElement.getAttribute("data-theme") === "dark";
  const tc = () => (isDark() ? "#cbd5e1" : "#334155");
  const gc = () => (isDark() ? "rgba(148,163,184,0.16)" : "#e2e8f0");
  const ac = () => (isDark() ? "#475569" : "#94a3b8");

  function axisCfg(name, extra = {}) {
    const fg = tc();
    return Object.assign(
      {
        name,
        nameLocation: "middle",
        nameGap: 24,
        nameTextStyle: { color: fg, fontSize: 10.5, fontWeight: 600 },
        axisLabel: { color: fg, fontSize: 10 },
        axisLine: { lineStyle: { color: ac() } },
        splitLine: { lineStyle: { color: gc() } },
      },
      extra
    );
  }

  function toast(msg) {
    const t = el("toastBox");
    t.textContent = msg;
    t.style.display = "block";
    clearTimeout(t._tid);
    t._tid = setTimeout(() => (t.style.display = "none"), 3200);
  }

  async function api(url, opts) {
    const r = await fetch(url, opts);
    if (!r.ok) {
      let msg = `HTTP ${r.status}`;
      try { const j = await r.json(); msg = j.detail || msg; } catch {}
      throw new Error(msg);
    }
    return r.json();
  }

  function switchTab(id) {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === id));
    document.querySelectorAll(".tab-pane").forEach((p) => p.classList.toggle("active", p.id === id));
    if (id === "t5") { fillLabConfigForm(); renderSamplePhotos(); }
    if (id === "t6") renderLabOrderPanel();
    setTimeout(() => Object.values(state.charts).forEach((c) => c && c.resize()), 30);
  }

  function chartOf(key, domId) {
    if (!window.echarts || !el(domId)) return null;
    if (!state.charts[key]) state.charts[key] = window.echarts.init(el(domId));
    return state.charts[key];
  }

  // ---- CONFIGURACIÓN DE INFORME, LOGOS, FIRMAS Y FOTOS (v1.2.0) ----

  function _showPreview(domId, b64, emptyTxt) {
    const box = el(domId);
    if (!box) return;
    if (b64) {
      box.innerHTML = `<img src="${b64}" alt="Vista previa" />`;
      box.classList.remove("upload-placeholder");
    } else {
      box.textContent = emptyTxt;
      box.classList.add("upload-placeholder");
    }
  }

  function fillLabConfigForm() {
    const c = state.reportCfg || {};
    const activeTpl = c.template_style || "iso_17025";
    document.querySelectorAll("#labTplCards .tpl-card").forEach((card) => {
      card.classList.toggle("active", card.dataset.tpl === activeTpl);
    });
    const set = (id, v) => { if (el(id)) el(id).value = v ?? ""; };
    set("lcLabName", c.lab_name);
    set("lcLabAccred", c.lab_accreditation);
    set("lcLabAddr", c.lab_address);
    set("lcReportNo", c.report_number);
    set("lcFormatCode", c.format_code);
    set("lcFormatRev", c.format_rev);
    set("lcClient", c.client_name);
    set("lcReqBy", c.requested_by);
    set("lcContract", c.contract_code);
    set("lcDateRec", c.date_received);
    set("lcDateEnd", c.date_end);
    set("lcDateIss", c.date_issued);
    set("lcTemp", c.ambient_temp_c);
    set("lcRh", c.ambient_rh_pct);
    if (el("lcCoverChk")) el("lcCoverChk").checked = c.include_cover_letter !== false;
    set("lcEqBal", c.equipment_balance);
    set("lcEqOven", c.equipment_oven);
    set("lcEqPress", c.equipment_press);
    set("lcOpName", c.operator_name);
    set("lcTechRev", c.tech_reviewer_name);
    set("lcDirector", c.director_name);
    set("lcObs", c.observations);

    _showPreview("prevLabLogo", c.logo_lab_b64, "Sin logo cargado");
    _showPreview("prevCliLogo", c.logo_client_b64, "Opcional");
    _showPreview("prevSigOp", c.sig_operator_b64, "Opcional");
    _showPreview("prevSigRev", c.sig_reviewer_b64, "Opcional");
    _showPreview("prevSigDir", c.sig_director_b64, "Opcional");
  }

  function collectLabConfigForm() {
    const active = document.querySelector("#labTplCards .tpl-card.active");
    return {
      ...state.reportCfg,
      template_style: active ? active.dataset.tpl : "iso_17025",
      include_cover_letter: el("lcCoverChk") ? el("lcCoverChk").checked : true,
      lab_name: el("lcLabName")?.value || "",
      lab_accreditation: el("lcLabAccred")?.value || "",
      lab_address: el("lcLabAddr")?.value || "",
      report_number: el("lcReportNo")?.value || "",
      format_code: el("lcFormatCode")?.value || "",
      format_rev: el("lcFormatRev")?.value || "",
      client_name: el("lcClient")?.value || "",
      requested_by: el("lcReqBy")?.value || "",
      contract_code: el("lcContract")?.value || "",
      date_received: el("lcDateRec")?.value || "",
      date_end: el("lcDateEnd")?.value || "",
      date_issued: el("lcDateIss")?.value || "",
      ambient_temp_c: el("lcTemp")?.value || "",
      ambient_rh_pct: el("lcRh")?.value || "",
      equipment_balance: el("lcEqBal")?.value || "",
      equipment_oven: el("lcEqOven")?.value || "",
      equipment_press: el("lcEqPress")?.value || "",
      operator_name: el("lcOpName")?.value || "",
      tech_reviewer_name: el("lcTechRev")?.value || "",
      director_name: el("lcDirector")?.value || "",
      observations: el("lcObs")?.value || "",
    };
  }

  async function saveLabConfig(silent = false) {
    const cfg = collectLabConfigForm();
    const res = await api("/api/report-config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cfg),
    });
    state.reportCfg = res.report_config;
    fillLabConfigForm();
    if (!silent) toast("Formato de informe, logos y firmas guardados.");
  }

  function renderSamplePhotos() {
    const grid = el("samplePhotosGrid");
    if (!grid || !state.sample) return;
    const photos = state.sample.photos || [];
    grid.innerHTML = photos.length
      ? photos.map((p, idx) => `
          <div class="photo-tile">
            <img src="${p.data_uri}" alt="${esc(p.title)}" />
            <strong style="font-size:11px;">${esc(p.category || "Muestra")}</strong>
            <input type="text" data-ph-title="${idx}" value="${esc(p.title || "")}" placeholder="Título" style="font-size:11px;" />
            <input type="text" data-ph-cap="${idx}" value="${esc(p.caption || "")}" placeholder="Descripción" style="font-size:10.5px;" />
            <button type="button" class="btn btn-xs" data-del-ph="${idx}">Quitar foto</button>
          </div>`).join("")
      : `<div style="font-size:11.5px;color:var(--text-muted);">Sin fotografías adjuntas en esta muestra.</div>`;

    grid.querySelectorAll("[data-ph-title]").forEach((inp) => {
      inp.onchange = () => { state.sample.photos[Number(inp.dataset.phTitle)].title = inp.value; };
    });
    grid.querySelectorAll("[data-ph-cap]").forEach((inp) => {
      inp.onchange = () => { state.sample.photos[Number(inp.dataset.phCap)].caption = inp.value; };
    });
    grid.querySelectorAll("[data-del-ph]").forEach((btn) => {
      btn.onclick = async () => {
        state.sample.photos.splice(Number(btn.dataset.delPh), 1);
        renderSamplePhotos();
        await runAnalyze();
      };
    });
  }

  // ---- ÓRDENES DE ENSAYO EN GEOLAB ----

  function renderLabOrderPanel() {
    const sel = el("glOrdSel");
    if (!sel) return;
    sel.innerHTML = state.orders.length
      ? state.orders.map((o) => `<option value="${o.id}">${esc(o.order_number)} (${esc(o.order_type || "suelos")})</option>`).join("")
      : `<option value="">Sin órdenes registradas</option>`;
    const ord = state.orders.find((o) => o.id === state.activeOrdId) || state.orders[0] || null;
    if (ord) {
      state.activeOrdId = ord.id;
      sel.value = String(ord.id);
      el("glOrdNum").value = ord.order_number || "OE-LAB-001";
      el("glOrdType").value = ord.order_type || "suelos";
      el("glOrdDate").value = ord.order_date || new Date().toISOString().slice(0, 10);
      el("glOrdProj").value = ord.project_name || "";
      el("glOrdCli").value = ord.client || "";
      el("glOrdReq").value = ord.requester || "";
      el("glOrdLab").value = ord.lab_name || state.reportCfg.lab_name || "";
      el("glOrdAsig").value = ord.assigned_to || "";
      el("glOrdDeliv").value = ord.date_delivery || "";
      el("glOrdNotes").value = ord.notes || "";
      state.ordItemsDraft = (ord.items || []).map((it) => ({ ...it, tests: { ...(it.tests || {}) } }));
    } else {
      state.activeOrdId = null;
      el("glOrdNum").value = "OE-LAB-2026-001";
      el("glOrdDate").value = new Date().toISOString().slice(0, 10);
      el("glOrdLab").value = state.reportCfg.lab_name || "";
      state.ordItemsDraft = [];
    }
    renderLabOrderTable();
  }

  function renderLabOrderTable() {
    const otype = el("glOrdType")?.value || "suelos";
    const cols = state.orderCatalog[otype] || state.orderCatalog.suelos || [];
    const tbl = el("glOrdTbl");
    if (!tbl) return;
    tbl.querySelector("thead").innerHTML = `<tr>
      <th>Sondeo</th><th>Muestra</th><th>Tipo</th><th>De (m)</th><th>A (m)</th><th>SUCS</th>
      ${cols.map((c) => `<th title="${esc(c.name)} (${esc(c.std)})">${esc(c.short)}<br><span style="font-weight:400;font-size:9px;">${esc(c.std)}</span></th>`).join("")}
      <th></th>
    </tr>`;
    const tbody = tbl.querySelector("tbody");
    tbody.innerHTML = state.ordItemsDraft.map((it, idx) => {
      const tpOpts = SAMPLE_TYPES.map((t) => `<option value="${t}" ${it.sample_type === t ? "selected" : ""}>${t}</option>`).join("");
      return `<tr data-r="${idx}">
        <td><input class="go-bh" value="${esc(it.borehole || "")}" style="width:66px;" /></td>
        <td><input class="go-smp" value="${esc(it.sample_code || "")}" style="width:60px;" /></td>
        <td><select class="go-tp" style="width:52px;">${tpOpts}</select></td>
        <td><input type="number" step="0.05" class="go-z0" value="${it.depth_from_m ?? 0}" style="width:54px;" /></td>
        <td><input type="number" step="0.05" class="go-z1" value="${it.depth_to_m ?? 1}" style="width:54px;" /></td>
        <td><input class="go-uscs" value="${esc(it.uscs || "")}" style="width:48px;" /></td>
        ${cols.map((c) => `<td><input type="checkbox" class="go-chk" data-k="${c.key}" ${it.tests?.[c.key] ? "checked" : ""} /></td>`).join("")}
        <td><button type="button" class="btn-del go-del">×</button></td>
      </tr>`;
    }).join("");

    tbody.querySelectorAll("tr").forEach((tr) => {
      const i = Number(tr.dataset.r);
      tr.querySelector(".go-bh").onchange = (e) => { state.ordItemsDraft[i].borehole = e.target.value; };
      tr.querySelector(".go-smp").onchange = (e) => { state.ordItemsDraft[i].sample_code = e.target.value; };
      tr.querySelector(".go-tp").onchange = (e) => { state.ordItemsDraft[i].sample_type = e.target.value; };
      tr.querySelector(".go-z0").onchange = (e) => { state.ordItemsDraft[i].depth_from_m = Number(e.target.value || 0); };
      tr.querySelector(".go-z1").onchange = (e) => { state.ordItemsDraft[i].depth_to_m = Number(e.target.value || 0); };
      tr.querySelector(".go-uscs").onchange = (e) => { state.ordItemsDraft[i].uscs = e.target.value; };
      tr.querySelectorAll(".go-chk").forEach((chk) => {
        chk.onchange = () => {
          state.ordItemsDraft[i].tests = state.ordItemsDraft[i].tests || {};
          state.ordItemsDraft[i].tests[chk.dataset.k] = chk.checked;
          updateLabOrderTotals();
        };
      });
      tr.querySelector(".go-del").onclick = () => { state.ordItemsDraft.splice(i, 1); renderLabOrderTable(); };
    });
    updateLabOrderTotals();
  }

  function updateLabOrderTotals() {
    const otype = el("glOrdType")?.value || "suelos";
    const cols = state.orderCatalog[otype] || state.orderCatalog.suelos || [];
    const tfoot = el("glOrdTbl")?.querySelector("tfoot");
    if (!tfoot) return;
    let grand = 0;
    const sums = cols.map((c) => {
      const cnt = state.ordItemsDraft.reduce((a, it) => a + (it.tests?.[c.key] ? 1 : 0), 0);
      grand += cnt;
      return cnt;
    });
    tfoot.innerHTML = `<tr class="order-tot"><td colspan="6" style="text-align:right!important;">TOTAL (${grand}):</td>${sums.map((n) => `<td>${n}</td>`).join("")}<td></td></tr>`;
    if (el("glOrdCount")) el("glOrdCount").textContent = `${state.ordItemsDraft.length} muestras · ${grand} ensayos`;
  }

  async function saveLabOrder(silent = false) {
    const payload = {
      id: state.activeOrdId,
      order_number: el("glOrdNum").value || "OE-LAB-001",
      order_type: el("glOrdType").value || "suelos",
      order_date: el("glOrdDate").value || "",
      project_name: el("glOrdProj").value || "",
      client: el("glOrdCli").value || "",
      requester: el("glOrdReq").value || "",
      lab_name: el("glOrdLab").value || "",
      assigned_to: el("glOrdAsig").value || "",
      date_delivery: el("glOrdDeliv").value || "",
      notes: el("glOrdNotes").value || "",
      items: state.ordItemsDraft,
    };
    const r = await api("/api/lab-orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.orders = r.orders || [];
    state.activeOrdId = r.id;
    renderLabOrderPanel();
    if (!silent) toast(`Orden ${payload.order_number} guardada.`);
    return r.id;
  }

  // ---- MUESTRAS Y RESULTADOS ----

  function fillTables() {
    const s = state.sample;
    if (!s) return;
    el("inName").value = s.name || "";
    el("inProj").value = s.project_name || "";
    if (el("inLabCode")) el("inLabCode").value = s.lab_sample_code || "";
    el("inBh").value = s.borehole || "";
    if (el("inRefSpt")) el("inRefSpt").value = s.ref_spt || "";
    if (el("inDepth")) el("inDepth").value = s.depth_m ?? 0;
    if (el("inAbsc")) el("inAbsc").value = s.abscissa || "";
    if (el("inMatDesc")) el("inMatDesc").value = s.material_desc || "";
    el("inWn").value = s.wn_pct ?? 20;
    el("inGs").value = s.gs ?? 2.67;
    if (el("inGammaNat")) el("inGammaNat").value = s.gamma_nat_kn_m3 ?? 18.0;
    el("inPlList").value = (s.pl_values || []).join(", ");
    el("inSigV0").value = (s.consolidation && s.consolidation.sigma_v0_kpa) ?? 75;
    el("inT50").value = (s.consolidation && s.consolidation.t50_min) ?? 12;

    el("tblSieves").innerHTML = (s.sieves || [])
      .map((sv, i) => `<tr><td><input data-sv="${i}" data-k="label" value="${esc(sv.label)}" /></td><td><input type="number" step="0.001" data-sv="${i}" data-k="mm" value="${sv.mm}" /></td><td><input type="number" step="0.1" data-sv="${i}" data-k="pct_pass" value="${sv.pct_pass}" /></td><td><button type="button" class="btn-del" data-del-sv="${i}">×</button></td></tr>`)
      .join("");
    el("tblLl").innerHTML = (s.ll_points || [])
      .map((p, i) => `<tr><td><input type="number" data-ll="${i}" data-k="blows" value="${p.blows}" /></td><td><input type="number" step="0.1" data-ll="${i}" data-k="w_pct" value="${p.w_pct}" /></td></tr>`)
      .join("");
    el("tblProctor").innerHTML = (s.proctor_points || [])
      .map((p, i) => `<tr><td><input type="number" step="0.1" data-pr="${i}" data-k="w_pct" value="${p.w_pct}" /></td><td><input type="number" step="0.05" data-pr="${i}" data-k="gamma_d_kn_m3" value="${p.gamma_d_kn_m3}" /></td><td><button type="button" class="btn-del" data-del-pr="${i}">×</button></td></tr>`)
      .join("");
    el("tblDs").innerHTML = (s.direct_shear || [])
      .map((p, i) => `<tr><td><input type="number" step="5" data-ds="${i}" data-k="sigma_n_kpa" value="${p.sigma_n_kpa}" /></td><td><input type="number" step="0.5" data-ds="${i}" data-k="tau_peak_kpa" value="${p.tau_peak_kpa}" /></td><td><button type="button" class="btn-del" data-del-ds="${i}">×</button></td></tr>`)
      .join("");
    el("tblTx").innerHTML = (s.triaxial_stages || [])
      .map((p, i) => `<tr><td><input type="number" data-tx="${i}" data-k="sigma3_kpa" value="${p.sigma3_kpa}" /></td><td><input type="number" data-tx="${i}" data-k="deviator_kpa" value="${p.deviator_kpa}" /></td><td><input type="number" data-tx="${i}" data-k="u_failure_kpa" value="${p.u_failure_kpa}" /></td></tr>`)
      .join("");
    if (el("tblUcs")) {
      el("tblUcs").innerHTML = (s.ucs_points || [])
        .map((p, i) => `<tr><td><input type="number" step="0.1" data-ucs="${i}" data-k="strain_pct" value="${p.strain_pct}" /></td><td><input type="number" step="0.5" data-ucs="${i}" data-k="stress_kpa" value="${p.stress_kpa}" /></td><td><button type="button" class="btn-del" data-del-ucs="${i}">×</button></td></tr>`)
        .join("");
    }
    const loads = (s.consolidation && s.consolidation.loads) || [];
    el("tblCons").innerHTML = loads
      .map((p, i) => `<tr><td><input type="number" step="5" data-cn="${i}" data-k="sigma_kpa" value="${p.sigma_kpa}" /></td><td><input type="number" step="0.01" data-cn="${i}" data-k="e" value="${p.e}" /></td></tr>`)
      .join("");

    renderSamplePhotos();
  }

  function collectInputs() {
    const s = state.sample;
    if (!s) return;
    s.name = el("inName").value || s.name;
    s.project_name = el("inProj").value || "";
    if (el("inLabCode")) s.lab_sample_code = el("inLabCode").value || "";
    s.borehole = el("inBh").value || "";
    if (el("inRefSpt")) s.ref_spt = el("inRefSpt").value || "";
    if (el("inDepth")) s.depth_m = Number(el("inDepth").value || 0);
    if (el("inAbsc")) s.abscissa = el("inAbsc").value || "";
    if (el("inMatDesc")) s.material_desc = el("inMatDesc").value || "";
    s.wn_pct = Number(el("inWn").value) || 0;
    s.gs = Number(el("inGs").value) || 2.67;
    if (el("inGammaNat")) s.gamma_nat_kn_m3 = Number(el("inGammaNat").value) || 0;
    s.pl_values = el("inPlList").value.split(",").map((x) => Number(x.trim())).filter((n) => !Number.isNaN(n) && n > 0);
    if (!s.consolidation) s.consolidation = { loads: [], unloads: [] };
    s.consolidation.sigma_v0_kpa = Number(el("inSigV0").value) || 75;
    s.consolidation.t50_min = Number(el("inT50").value) || 12;

    document.querySelectorAll("[data-sv]").forEach((inp) => { const o = s.sieves[Number(inp.dataset.sv)]; if (o) o[inp.dataset.k] = inp.type === "number" ? Number(inp.value) : inp.value; });
    document.querySelectorAll("[data-ll]").forEach((inp) => { const o = s.ll_points[Number(inp.dataset.ll)]; if (o) o[inp.dataset.k] = Number(inp.value); });
    document.querySelectorAll("[data-pr]").forEach((inp) => { const o = s.proctor_points[Number(inp.dataset.pr)]; if (o) o[inp.dataset.k] = Number(inp.value); });
    document.querySelectorAll("[data-ds]").forEach((inp) => { const o = s.direct_shear[Number(inp.dataset.ds)]; if (o) o[inp.dataset.k] = Number(inp.value); });
    document.querySelectorAll("[data-tx]").forEach((inp) => { const o = s.triaxial_stages[Number(inp.dataset.tx)]; if (o) o[inp.dataset.k] = Number(inp.value); });
    document.querySelectorAll("[data-ucs]").forEach((inp) => { const o = (s.ucs_points || [])[Number(inp.dataset.ucs)]; if (o) o[inp.dataset.k] = Number(inp.value); });
    document.querySelectorAll("[data-cn]").forEach((inp) => { const o = s.consolidation.loads[Number(inp.dataset.cn)]; if (o) o[inp.dataset.k] = Number(inp.value); });
  }

  function renderMohrSvg(tx) {
    const circles = tx.circles || [];
    if (!circles.length) return;
    const maxS = Math.max(...circles.map((c) => c.sigma1_eff_kpa), 100) * 1.12;
    const w = 780, h = 230, padL = 54, padR = 24, padT = 20, padB = 36;
    const pw = w - padL - padR, ph = h - padT - padB;
    const scale = Math.min(pw / maxS, ph / (maxS * 0.52));
    const px = (x) => padL + x * scale;
    const py = (y) => h - padB - y * scale;
    const fg = tc(), grid = gc();
    const step = maxS > 400 ? 100 : maxS > 180 ? 50 : 25;
    let ticks = "";
    for (let v = 0; v <= maxS; v += step) {
      const gx = px(v);
      if (gx > w - padR + 2) break;
      ticks += `<line x1="${gx.toFixed(1)}" y1="${padT}" x2="${gx.toFixed(1)}" y2="${py(0).toFixed(1)}" stroke="${grid}" stroke-width="1"/>`;
      ticks += `<text x="${gx.toFixed(1)}" y="${(py(0) + 14).toFixed(1)}" text-anchor="middle" font-size="9.5" fill="${fg}">${Math.round(v)}</text>`;
    }
    const maxT = ph / scale;
    for (let v = step; v <= maxT; v += step) {
      const gy = py(v);
      if (gy < padT - 2) break;
      ticks += `<line x1="${padL}" y1="${gy.toFixed(1)}" x2="${w - padR}" y2="${gy.toFixed(1)}" stroke="${grid}" stroke-width="1"/>`;
      ticks += `<text x="${padL - 8}" y="${(gy + 3).toFixed(1)}" text-anchor="end" font-size="9.5" fill="${fg}">${Math.round(v)}</text>`;
    }
    const arcs = circles.map((c, idx) => {
      const rPx = c.radius_kpa * scale;
      const cx = px(c.center_kpa), cy = py(0);
      const col = ["#145388", "#0f766e", "#b45309"][idx % 3];
      return `<path d="M ${(cx - rPx).toFixed(1)} ${cy.toFixed(1)} A ${rPx.toFixed(1)} ${rPx.toFixed(1)} 0 0 1 ${(cx + rPx).toFixed(1)} ${cy.toFixed(1)}" fill="none" stroke="${col}" stroke-width="2.4"/>`;
    });
    const tanP = Math.tan((tx.phi_eff_deg * Math.PI) / 180);
    const y0 = py(tx.c_eff_kpa), y1 = py(tx.c_eff_kpa + maxS * 0.92 * tanP);
    el("svgMohr").innerHTML = `
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="100%" style="font-family:Segoe UI,sans-serif;">
        ${ticks}
        <line x1="${padL}" y1="${py(0)}" x2="${w - padR}" y2="${py(0)}" stroke="${ac()}" stroke-width="1.2"/>
        <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${py(0)}" stroke="${ac()}" stroke-width="1.2"/>
        ${arcs.join("")}
        <line x1="${px(0)}" y1="${y0.toFixed(1)}" x2="${px(maxS * 0.92).toFixed(1)}" y2="${Math.max(padT, y1).toFixed(1)}" stroke="#dc2626" stroke-width="2.2" stroke-dasharray="6,3"/>
        <text x="${padL + 10}" y="${padT + 14}" font-size="11.5" font-weight="700" fill="#dc2626">Triaxial ${tx.test_type}: c' = ${tx.c_eff_kpa} kPa · φ' = ${tx.phi_eff_deg}° (R² = ${tx.r2})</text>
        <text x="${w * 0.5}" y="${h - 6}" text-anchor="middle" font-size="10.5" font-weight="600" fill="${fg}">Esfuerzo normal efectivo σ' (kPa)</text>
        <text x="15" y="${(padT + py(0)) * 0.5}" text-anchor="middle" font-size="10.5" font-weight="600" fill="${fg}" transform="rotate(-90 15 ${(padT + py(0)) * 0.5})">τ (kPa)</text>
      </svg>`;
  }

  function renderResults() {
    const r = state.res;
    if (!r) return;
    const cl = r.classification, att = cl.atterberg, pr = r.proctor, cbr = r.cbr, ds = r.direct_shear, tx = r.triaxial, con = r.consolidation;
    const ucs = r.ucs || {}, ph = r.phases || {};
    const fg = tc();

    el("kUscs").textContent = cl.uscs;
    el("kAashto").textContent = cl.aashto;
    el("kAtt").textContent = `${att.ll_pct} / ${att.pl_pct} / ${att.pi_pct}`;
    el("kCbr").textContent = `${pr.gamma_d_max_kn_m3} · CBR ${cbr.cbr_95_pct}%`;
    el("kShear").textContent = ucs.has_data ? `qu ${ucs.qu_kpa} · c' ${ds.c_kpa}` : `${ds.c_kpa} kPa · ${ds.phi_deg}°`;
    el("kCons").textContent = `${con.cc} · OCR ${con.ocr}`;

    el("clSummaryNote").innerHTML = `<strong>${cl.uscs} — ${cl.uscs_name}</strong> · Grava ${cl.gravel_pct}% · Arena ${cl.sand_pct}% · Finos ${cl.fines_pct}% · ${cl.subgrade_rating}`;
    if (el("phaseMiniBox")) el("phaseMiniBox").textContent = `γd=${ph.gamma_d_kn_m3 ?? "-"} · e0=${ph.void_ratio_e ?? "-"} · Sr=${ph.saturation_sr_pct ?? "-"}%`;
    if (el("phasePills")) {
      el("phasePills").innerHTML = `
        <span class="phase-pill">γ<sub>nat</sub> = ${ph.gamma_nat_kn_m3 ?? "-"} kN/m³</span>
        <span class="phase-pill">γ<sub>d</sub> = ${ph.gamma_d_kn_m3 ?? "-"} kN/m³</span>
        <span class="phase-pill">e<sub>0</sub> = ${ph.void_ratio_e ?? "-"}</span>
        <span class="phase-pill">n = ${ph.porosity_n_pct ?? "-"}%</span>
        <span class="phase-pill">S<sub>r</sub> = ${ph.saturation_sr_pct ?? "-"}%</span>`;
    }
    if (el("ucsNote")) {
      el("ucsNote").innerHTML = ucs.has_data
        ? `<strong>q<sub>u</sub> = ${ucs.qu_kpa} kPa</strong> · <strong>S<sub>u</sub> = ${ucs.su_kpa} kPa</strong> · ε<sub>falla</sub> = ${ucs.eps_fail_pct}% · <strong>E<sub>50</sub> = ${ucs.e50_mpa} MPa</strong> (${ucs.consistency})`
        : `Sin puntos UCS cargados (suelo granular o no ensayado). Pulsa "+ Punto" para ingresar curva esfuerzo-deformación.`;
    }
    el("lblDvals").textContent = `D60=${cl.d60_mm ?? "-"} · D30=${cl.d30_mm ?? "-"} · D10=${cl.d10_mm ?? "-"} · Cu=${cl.cu ?? "-"} · Cc=${cl.cc ?? "-"}`;

    el("tblCbr").innerHTML = (cbr.specimens || [])
      .map((sp) => `<tr><td class="mono">${sp.blows}</td><td class="mono">${sp.gamma_d_kn_m3}</td><td class="mono">${sp.cbr_01_pct}%</td><td class="mono">${sp.cbr_02_pct}%</td><td class="mono"><strong>${sp.cbr_pct}%</strong></td></tr>`)
      .join("");
    el("cbrNote").innerHTML = `<strong>CBR 95% = ${cbr.cbr_95_pct}%</strong> · CBR 98% = ${cbr.cbr_98_pct}% · Módulo Resiliente <strong>M<sub>r</sub> = ${cbr.mr_95_mpa} MPa</strong> (AASHTO)`;
    el("dsNote").innerHTML = `Envolvente Mohr-Coulomb: <strong>c' = ${ds.c_kpa} kPa</strong> · <strong>φ' = ${ds.phi_deg}°</strong> (R² = ${ds.r2})`;
    el("txNote").innerHTML = `Triaxial ${tx.test_type}: <strong>c' = ${tx.c_eff_kpa} kPa</strong> · <strong>φ' = ${tx.phi_eff_deg}°</strong> (R² = ${tx.r2})`;
    el("consNote").innerHTML = `<strong>C<sub>c</sub> = ${con.cc}</strong> · C<sub>r</sub> = ${con.cr} · σ'<sub>p</sub> = ${con.sigma_p_kpa} kPa · <strong>OCR = ${con.ocr}</strong> (${con.state}) · C<sub>v</sub> = ${con.cv_m2_yr} m²/año`;

    const chGrad = chartOf("grad", "chGrad");
    if (chGrad) {
      const svs = [...(state.sample.sieves || [])].filter((x) => x.mm > 0).sort((a, b) => a.mm - b.mm);
      chGrad.setOption({
        textStyle: { color: fg }, tooltip: { trigger: "axis" }, grid: { left: 54, right: 20, top: 18, bottom: 42 },
        xAxis: axisCfg("Abertura / Diámetro (mm)", { type: "log", inverse: true, min: 0.001, max: 100 }),
        yAxis: axisCfg("% Pasa", { type: "value", min: 0, max: 100, nameGap: 36 }),
        series: [{ name: "% Pasa", type: "line", smooth: 0.2, data: svs.map((x) => [x.mm, x.pct_pass]), itemStyle: { color: "#145388" }, areaStyle: { color: "rgba(20,83,136,0.14)" } }],
      });
    }
    const chCas = chartOf("cas", "chCasagrande");
    if (chCas) {
      chCas.setOption({
        textStyle: { color: fg }, tooltip: {}, grid: { left: 52, right: 18, top: 34, bottom: 40 },
        legend: { top: 2, data: ["Línea A", "Línea U", "Muestra"], textStyle: { color: fg, fontSize: 10 } },
        xAxis: axisCfg("Límite Líquido LL (%)", { type: "value", min: 0, max: 100 }),
        yAxis: axisCfg("Índice Plasticidad IP (%)", { type: "value", min: 0, max: 65, nameGap: 34 }),
        series: [
          { name: "Línea A", type: "line", showSymbol: false, data: [[20, 0], [100, 58.4]], lineStyle: { color: "#0f766e", width: 2 } },
          { name: "Línea U", type: "line", showSymbol: false, data: [[8, 0], [80, 64.8]], lineStyle: { color: "#94a3b8", type: "dashed" } },
          { name: "Muestra", type: "scatter", symbolSize: 12, data: [[att.ll_pct, att.pi_pct]], itemStyle: { color: "#dc2626" } },
        ],
      });
    }
    const chFl = chartOf("flow", "chFlow");
    if (chFl) {
      const lls = (state.sample.ll_points || []).filter((p) => p.blows > 0);
      let fitLine = [];
      if (lls.length >= 2) {
        const xs = lls.map((p) => Math.log10(p.blows)), ys = lls.map((p) => p.w_pct);
        const mx = xs.reduce((a, b) => a + b, 0) / xs.length, my = ys.reduce((a, b) => a + b, 0) / ys.length;
        const den = xs.reduce((a, x) => a + (x - mx) ** 2, 0) || 1;
        const slope = xs.reduce((a, x, i) => a + (x - mx) * (ys[i] - my), 0) / den;
        const ic = my - slope * mx;
        fitLine = [[12, Number((ic + slope * Math.log10(12)).toFixed(2))], [45, Number((ic + slope * Math.log10(45)).toFixed(2))]];
      }
      chFl.setOption({
        textStyle: { color: fg }, tooltip: {}, grid: { left: 52, right: 18, top: 30, bottom: 40 },
        legend: { top: 2, data: ["Ensayos", "Ajuste", "LL (N=25)"], textStyle: { color: fg, fontSize: 10 } },
        xAxis: axisCfg("Número de Golpes N", { type: "log", min: 10, max: 50 }),
        yAxis: axisCfg("Humedad w (%)", { type: "value", scale: true, nameGap: 36 }),
        series: [
          { name: "Ajuste", type: "line", showSymbol: false, data: fitLine, lineStyle: { color: "#0284c7", width: 1.8 } },
          { name: "Ensayos", type: "scatter", symbolSize: 9, data: lls.map((p) => [p.blows, p.w_pct]), itemStyle: { color: "#145388" } },
          { name: "LL (N=25)", type: "scatter", symbolSize: 12, data: [[25, att.ll_pct]], itemStyle: { color: "#dc2626" }, markLine: { silent: true, symbol: "none", label: { position: "insideEndTop", formatter: "N=25", fontSize: 9.5, color: "#dc2626" }, lineStyle: { type: "dashed", color: "#dc2626", width: 1 }, data: [{ xAxis: 25 }] } },
        ],
      });
    }
    const chPr = chartOf("pr", "chProctor");
    if (chPr) {
      chPr.setOption({
        textStyle: { color: fg }, tooltip: { trigger: "axis" },
        legend: { top: 2, data: ["Ajuste Proctor", "Cero Vacíos (Sr=100%)", "Ensayos"], textStyle: { color: fg, fontSize: 10.5 } },
        grid: { left: 58, right: 20, top: 34, bottom: 42 },
        xAxis: axisCfg("Humedad w (%)", { type: "value", scale: true }),
        yAxis: axisCfg("Peso unitario seco γd (kN/m³)", { type: "value", scale: true, nameGap: 42 }),
        series: [
          { name: "Ajuste Proctor", type: "line", showSymbol: false, data: pr.curve.map((p) => [p.w_pct, p.gamma_d_kn_m3]), itemStyle: { color: "#0f766e" } },
          { name: "Cero Vacíos (Sr=100%)", type: "line", showSymbol: false, data: pr.zav_curve.map((p) => [p.w_pct, p.gamma_d_kn_m3]), lineStyle: { type: "dashed", color: "#0284c7" } },
          { name: "Ensayos", type: "scatter", symbolSize: 10, data: pr.points.map((p) => [p.w_pct, p.gamma_d_kn_m3]), itemStyle: { color: "#dc2626" } },
        ],
      });
    }
    const chCbr = chartOf("cbr", "chCbr");
    if (chCbr) {
      chCbr.setOption({
        textStyle: { color: fg }, tooltip: {}, grid: { left: 54, right: 20, top: 20, bottom: 42 },
        xAxis: axisCfg("Peso unitario seco γd (kN/m³)", { type: "value", scale: true }),
        yAxis: axisCfg("CBR (%)", { type: "value", nameGap: 36 }),
        series: [{ type: "line", smooth: true, symbolSize: 9, data: (cbr.specimens || []).map((p) => [p.gamma_d_kn_m3, p.cbr_pct]), itemStyle: { color: "#145388" } }],
      });
    }
    const chDs = chartOf("ds", "chDs");
    if (chDs) {
      chDs.setOption({
        textStyle: { color: fg }, tooltip: {}, grid: { left: 54, right: 20, top: 20, bottom: 42 },
        xAxis: axisCfg("Esfuerzo normal efectivo σ'n (kPa)", { type: "value", min: 0 }),
        yAxis: axisCfg("Resistencia al corte τ pico (kPa)", { type: "value", min: 0, nameGap: 38 }),
        series: [
          { type: "line", showSymbol: false, data: ds.envelope.map((p) => [p.sigma_n_kpa, p.tau_kpa]), itemStyle: { color: "#145388" } },
          { type: "scatter", symbolSize: 11, data: ds.points.map((p) => [p.sigma_n_kpa, p.tau_peak_kpa]), itemStyle: { color: "#dc2626" } },
        ],
      });
    }
    renderMohrSvg(tx);
    const chUcs = chartOf("ucs", "chUcs");
    if (chUcs) {
      const upts = (ucs.points || []).map((p) => [p.strain_pct, p.stress_kpa]);
      chUcs.setOption({
        textStyle: { color: fg }, tooltip: { trigger: "axis" }, grid: { left: 56, right: 20, top: 24, bottom: 40 },
        xAxis: axisCfg("Deformación Axial ε (%)", { type: "value", min: 0 }),
        yAxis: axisCfg("Esfuerzo Axial σ (kPa)", { type: "value", min: 0, nameGap: 40 }),
        series: [{
          name: "σ (kPa)", type: "line", smooth: 0.25, symbolSize: 8, data: upts,
          itemStyle: { color: "#0f766e" }, areaStyle: { color: "rgba(15,118,110,0.12)" },
          markPoint: ucs.has_data ? { data: [{ name: "qu", coord: [ucs.eps_fail_pct, ucs.qu_kpa], value: `qu=${ucs.qu_kpa}` }] } : undefined,
        }],
      });
    }
    const chCon = chartOf("con", "chCons");
    if (chCon) {
      chCon.setOption({
        textStyle: { color: fg }, tooltip: { trigger: "axis" },
        legend: { top: 2, data: ["Rama de Carga", "Descarga"], textStyle: { color: fg, fontSize: 10.5 } },
        grid: { left: 60, right: 22, top: 34, bottom: 42 },
        xAxis: axisCfg("Esfuerzo efectivo vertical σ'v (kPa)", { type: "log" }),
        yAxis: axisCfg("Relación de vacíos e", { type: "value", scale: true, nameGap: 42 }),
        series: [
          { name: "Rama de Carga", type: "line", symbolSize: 8, data: con.loads.map((p) => [p.sigma_kpa, p.e]), itemStyle: { color: "#b45309" } },
          { name: "Descarga", type: "line", symbolSize: 7, data: con.unloads.map((p) => [p.sigma_kpa, p.e]), lineStyle: { type: "dashed", color: "#64748b" } },
        ],
      });
    }
    updateSettlement1D(con);
    el("sbLeft").textContent = `${state.sample.name} · ${cl.uscs} / ${cl.aashto} · c'=${ds.c_kpa} kPa, φ'=${ds.phi_deg}°`;
    el("sbRight").textContent = `CBR 95% = ${cbr.cbr_95_pct}% | Cc = ${con.cc}`;
  }

  function updateSettlement1D(con) {
    const box = el("setResultBox"), badge = el("setStateBadge");
    if (!box || !con) return;
    const H = Math.max(0.1, Number(el("inSetH")?.value) || 4.0);
    const dSig = Math.max(0.1, Number(el("inSetDsig")?.value) || 80.0);
    const drainDiv = Number(el("selSetDrain")?.value) || 2;
    const s0 = Math.max(1.0, Number(con.sigma_v0_kpa || 60.0));
    const sp = Math.max(s0, Number(con.sigma_p_kpa || s0));
    const sf = s0 + dSig;
    const e0 = Number((con.loads && con.loads[0] && con.loads[0].e) || 1.15);
    const cc = Number(con.cc || 0.3), cr = Number(con.cr || 0.06);
    let dh_m = 0, mode = "";
    if (s0 >= sp * 0.98) { dh_m = (cc * H / (1 + e0)) * Math.log10(sf / s0); mode = "Normalmente Consolidado (NC)"; }
    else if (sf <= sp) { dh_m = (cr * H / (1 + e0)) * Math.log10(sf / s0); mode = "Sobreconsolidado (σ'v0 + Δσ ≤ σ'p)"; }
    else { dh_m = (cr * H / (1 + e0)) * Math.log10(sp / s0) + (cc * H / (1 + e0)) * Math.log10(sf / sp); mode = "Transición OC → NC (cruza σ'p)"; }
    const dh_cm = dh_m * 100.0;
    const cv_cm2_min = Math.max(1e-4, Number(con.cv_cm2_s || 0.0005) * 60.0);
    const hdr_cm = (H * 100.0) / drainDiv;
    const t90_days = (0.848 * hdr_cm * hdr_cm) / (cv_cm2_min * 1440.0);
    if (badge) badge.textContent = mode;
    box.innerHTML = `<strong>ΔH primario = ${dh_cm.toFixed(2)} cm</strong> (${(dh_cm * 10).toFixed(1)} mm) · σ'vf = ${sf.toFixed(1)} kPa (σ'p = ${sp.toFixed(1)} kPa) · <strong>t<sub>90</sub> ≈ ${t90_days.toFixed(0)} días</strong> (${(t90_days / 30.4).toFixed(1)} meses)`;
  }

  async function runAnalyze() {
    collectInputs();
    await api(`/api/samples/${state.sid}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(state.sample) });
    state.res = await api(`/api/samples/${state.sid}/analyze`, { method: "POST" });
    renderResults();
  }

  async function loadSample(sid) {
    state.sid = sid;
    state.sample = await api(`/api/samples/${sid}`);
    fillTables();
    state.res = await api(`/api/samples/${sid}/analyze`, { method: "POST" });
    renderResults();
  }

  async function refreshList(selectId) {
    const r = await api("/api/samples");
    const list = r.samples || [];
    el("selSample").innerHTML = list.map((x) => `<option value="${x.id}">${esc(x.name)}</option>`).join("");
    const useId = selectId || (list[0] && list[0].id);
    if (useId) {
      el("selSample").value = String(useId);
      await loadSample(useId);
    }
  }

  async function loadPreset(key) {
    if (!key) return;
    const r = await api(`/api/samples/preset/${encodeURIComponent(key)}`, { method: "POST" });
    await refreshList(r.id);
    toast(`Muestra cargada: ${r.sample.name}`);
  }

  async function download(fmt) {
    if (!state.sid) return;
    const tpl = encodeURIComponent(state.reportCfg?.template_style || "iso_17025");
    window.location.href = `/api/samples/${state.sid}/export/${fmt}?template=${tpl}`;
  }

  async function downloadSummary(fmt) {
    window.location.href = `/api/samples/export/summary-${fmt}`;
  }

  async function openPdfPreview(kind = "single") {
    const box = el("labPdfPreviewBox");
    const frame = el("labPdfPreviewFrame");
    if (!box || !frame) return;
    await saveLabConfig(true);
    box.style.display = "block";
    if (kind === "summary") {
      frame.src = `/api/samples/export/summary-pdf?inline=1&_ts=${Date.now()}`;
    } else if (state.sid) {
      const tpl = encodeURIComponent(state.reportCfg?.template_style || "iso_17025");
      frame.src = `/api/samples/${state.sid}/export/pdf?template=${tpl}&inline=1&_ts=${Date.now()}`;
    }
  }

  function _wireImgUpload(inpId, key) {
    const inp = el(inpId);
    if (!inp) return;
    inp.onchange = (e) => {
      const f = e.target.files[0];
      if (!f) return;
      const rdr = new FileReader();
      rdr.onload = async () => {
        state.reportCfg[key] = rdr.result;
        fillLabConfigForm();
        await saveLabConfig(true);
        toast("Imagen guardada en el formato.");
      };
      rdr.readAsDataURL(f);
    };
  }

  async function init() {
    document.querySelectorAll(".tab-btn").forEach((b) => (b.onclick = () => switchTab(b.dataset.tab)));
    // Menú desplegable por clic (estándar escritorio)
    document.querySelectorAll(".menu-btn").forEach((btn) => {
      btn.onclick = (e) => {
        e.stopPropagation();
        const grp = btn.closest(".menu-group");
        const wasOpen = grp.classList.contains("open");
        document.querySelectorAll(".menu-group.open").forEach((g) => g.classList.remove("open"));
        if (!wasOpen) grp.classList.add("open");
      };
    });
    document.addEventListener("click", () => {
      document.querySelectorAll(".menu-group.open").forEach((g) => g.classList.remove("open"));
    });
    document.querySelectorAll(".menu-dropdown button").forEach((b) => {
      b.addEventListener("click", () => document.querySelectorAll(".menu-group.open").forEach((g) => g.classList.remove("open")));
    });

    // Atajos de teclado globales (Ctrl+S, F5, Ctrl+P, Alt+1..6)
    document.addEventListener("keydown", async (e) => {
      if (e.key === "F5") {
        e.preventDefault();
        await runAnalyze();
        toast("Todos los ensayos recalculados.");
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        const active = document.querySelector(".tab-pane.active")?.id;
        if (active === "t5") await saveLabConfig(false);
        else if (active === "t6") await saveLabOrder(false);
        else { await runAnalyze(); toast("Muestra guardada y recalculada."); }
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "p") {
        e.preventDefault();
        download("pdf");
      } else if (e.altKey && e.key >= "1" && e.key <= "6") {
        e.preventDefault();
        switchTab(`t${e.key}`);
      }
    });

    document.querySelectorAll("[data-preset]").forEach((b) => (b.onclick = () => loadPreset(b.dataset.preset)));
    el("selPreset").onchange = (e) => { if (e.target.value) { loadPreset(e.target.value); e.target.value = ""; } };
    el("selSample").onchange = () => loadSample(Number(el("selSample").value));
    el("btnCalcAll").onclick = async () => { await runAnalyze(); toast("Todos los ensayos recalculados."); };
    el("btnRecalcT1").onclick = runAnalyze;
    el("mSave").onclick = async () => { await runAnalyze(); toast("Muestra guardada."); };
    el("btnTheme").onclick = () => {
      const root = document.documentElement;
      root.setAttribute("data-theme", root.getAttribute("data-theme") === "dark" ? "light" : "dark");
      renderResults();
    };
    el("btnAddSieve").onclick = () => { collectInputs(); state.sample.sieves.push({ label: "Tamiz", mm: 0.25, pct_pass: 50 }); fillTables(); };
    el("btnAddProctor").onclick = () => { collectInputs(); state.sample.proctor_points.push({ w_pct: 15, gamma_d_kn_m3: 17.5 }); fillTables(); };
    el("btnAddDs").onclick = () => { collectInputs(); state.sample.direct_shear.push({ sigma_n_kpa: 300, tau_peak_kpa: 115 }); fillTables(); };
    if (el("btnAddUcs")) {
      el("btnAddUcs").onclick = () => {
        collectInputs();
        state.sample.ucs_points = state.sample.ucs_points || [];
        const lastE = state.sample.ucs_points.length ? state.sample.ucs_points[state.sample.ucs_points.length - 1].strain_pct : 0;
        state.sample.ucs_points.push({ strain_pct: Number((lastE + 1.0).toFixed(1)), stress_kpa: 50.0 });
        fillTables();
      };
    }
    if (el("btnTogglePdfPreview")) el("btnTogglePdfPreview").onclick = () => openPdfPreview("single");
    if (el("btnPrevSinglePdf")) el("btnPrevSinglePdf").onclick = () => openPdfPreview("single");
    if (el("btnPrevSummaryPdf")) el("btnPrevSummaryPdf").onclick = () => openPdfPreview("summary");
    if (el("btnHidePdfPreview")) el("btnHidePdfPreview").onclick = () => { el("labPdfPreviewBox").style.display = "none"; };
    ["inSetH", "inSetDsig", "selSetDrain"].forEach((id) => {
      if (el(id)) el(id).addEventListener("input", () => { if (state.res && state.res.consolidation) updateSettlement1D(state.res.consolidation); });
      if (el(id)) el(id).addEventListener("change", () => { if (state.res && state.res.consolidation) updateSettlement1D(state.res.consolidation); });
    });

    // Plantillas, logos y firmas
    document.querySelectorAll("#labTplCards .tpl-card").forEach((card) => {
      card.onclick = () => {
        document.querySelectorAll("#labTplCards .tpl-card").forEach((c) => c.classList.remove("active"));
        card.classList.add("active");
        state.reportCfg.template_style = card.dataset.tpl;
      };
    });
    el("btnSaveLabCfg").onclick = () => saveLabConfig(false);
    el("btnExpPdfTpl").onclick = async () => { await saveLabConfig(true); download("pdf"); };
    el("btnExpXlsxTpl").onclick = async () => { await saveLabConfig(true); download("xlsx"); };
    _wireImgUpload("upLabLogo", "logo_lab_b64");
    _wireImgUpload("upCliLogo", "logo_client_b64");
    _wireImgUpload("upSigOp", "sig_operator_b64");
    _wireImgUpload("upSigRev", "sig_reviewer_b64");
    _wireImgUpload("upSigDir", "sig_director_b64");
    document.querySelectorAll("[data-clear-lc]").forEach((btn) => {
      btn.onclick = async () => {
        state.reportCfg[btn.dataset.clearLc] = "";
        fillLabConfigForm();
        await saveLabConfig(true);
      };
    });

    // Fotos de muestra
    el("upSamplePhoto").onchange = (e) => {
      const f = e.target.files[0];
      if (!f || !state.sample) return;
      const rdr = new FileReader();
      rdr.onload = async () => {
        state.sample.photos = state.sample.photos || [];
        state.sample.photos.push({
          title: f.name.replace(/\.[^.]+$/, ""),
          category: el("selPhotoCat")?.value || "Muestra Inicial",
          caption: "Registro fotográfico de laboratorio",
          data_uri: rdr.result,
        });
        renderSamplePhotos();
        await runAnalyze();
        toast("Fotografía agregada al informe.");
      };
      rdr.readAsDataURL(f);
    };

    // Órdenes de ensayo
    el("glOrdSel").onchange = (e) => { state.activeOrdId = e.target.value ? Number(e.target.value) : null; renderLabOrderPanel(); };
    el("glOrdType").onchange = () => renderLabOrderTable();
    el("btnGlNewOrd").onclick = () => {
      state.activeOrdId = null;
      el("glOrdNum").value = `OE-LAB-2026-${String(state.orders.length + 1).padStart(3, "0")}`;
      state.ordItemsDraft = [];
      renderLabOrderTable();
    };
    el("btnGlAddRow").onclick = () => {
      state.ordItemsDraft.push({
        borehole: state.sample?.borehole || "P-01",
        sample_code: `M-${String(state.ordItemsDraft.length + 1).padStart(2, "0")}`,
        sample_type: "SS", depth_from_m: 1.5, depth_to_m: 2.0, uscs: "CL",
        tests: { w_nat: true, gran_lav: true, atterberg: true },
      });
      renderLabOrderTable();
    };
    el("btnGlSaveOrd").onclick = () => saveLabOrder(false);
    el("btnGlDelOrd").onclick = async () => {
      if (!state.activeOrdId) return;
      const r = await api(`/api/lab-orders/${state.activeOrdId}`, { method: "DELETE" });
      state.orders = r.orders || [];
      state.activeOrdId = state.orders[0]?.id || null;
      renderLabOrderPanel();
      toast("Orden eliminada.");
    };
    el("btnGlOrdPdf").onclick = async () => { const id = await saveLabOrder(true); if (id) window.location.href = `/api/lab-orders/${id}/export/pdf`; };
    el("btnGlOrdXlsx").onclick = async () => { const id = await saveLabOrder(true); if (id) window.location.href = `/api/lab-orders/${id}/export/xlsx`; };
    el("inImportGeorder").onchange = async (e) => {
      const f = e.target.files[0];
      if (!f) return;
      const fd = new FormData();
      fd.append("file", f);
      const r = await api("/api/lab-orders/import-georder?create_samples=true", { method: "POST", body: fd });
      state.orders = r.orders || [];
      state.activeOrdId = r.order_id;
      renderLabOrderPanel();
      await refreshList(r.created_sample_ids?.[0]);
      toast(`Orden importada (${r.created_sample_ids?.length || 0} muestras creadas).`);
    };

    document.body.addEventListener("click", (e) => {
      const dSv = e.target.closest("[data-del-sv]");
      if (dSv && state.sample.sieves.length > 2) { collectInputs(); state.sample.sieves.splice(Number(dSv.dataset.delSv), 1); fillTables(); }
      const dPr = e.target.closest("[data-del-pr]");
      if (dPr && state.sample.proctor_points.length > 3) { collectInputs(); state.sample.proctor_points.splice(Number(dPr.dataset.delPr), 1); fillTables(); }
      const dDs = e.target.closest("[data-del-ds]");
      if (dDs && state.sample.direct_shear.length > 2) { collectInputs(); state.sample.direct_shear.splice(Number(dDs.dataset.delDs), 1); fillTables(); }
      const dUc = e.target.closest("[data-del-ucs]");
      if (dUc && (state.sample.ucs_points || []).length > 0) { collectInputs(); state.sample.ucs_points.splice(Number(dUc.dataset.delUcs), 1); fillTables(); }
    });

    const qp = new URLSearchParams(window.location.search);
    if (qp.get("theme") === "dark") document.documentElement.setAttribute("data-theme", "dark");

    const [cfgRes, ordRes] = await Promise.all([api("/api/report-config"), api("/api/lab-orders")]);
    state.reportCfg = cfgRes.report_config || {};
    state.orders = ordRes.orders || [];
    state.orderCatalog = ordRes.catalog || {};
    state.activeOrdId = state.orders[0]?.id || null;
    fillLabConfigForm();
    renderLabOrderPanel();
    await refreshList();
    if (qp.get("tab")) switchTab(qp.get("tab"));
  }

  document.addEventListener("DOMContentLoaded", init);
  return { download, downloadSummary, openPdfPreview, runAnalyze };
})();
