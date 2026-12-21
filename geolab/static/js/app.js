window.GeoLabApp = (() => {
  const state = { sid: null, sample: null, res: null, charts: {} };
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
    t._tid = setTimeout(() => (t.style.display = "none"), 3000);
  }

  async function api(url, opts) {
    const r = await fetch(url, opts);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }

  function switchTab(id) {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === id));
    document.querySelectorAll(".tab-pane").forEach((p) => p.classList.toggle("active", p.id === id));
    setTimeout(() => Object.values(state.charts).forEach((c) => c && c.resize()), 30);
  }

  function chartOf(key, domId) {
    if (!window.echarts || !el(domId)) return null;
    if (!state.charts[key]) state.charts[key] = window.echarts.init(el(domId));
    return state.charts[key];
  }

  function fillTables() {
    const s = state.sample;
    if (!s) return;
    el("inName").value = s.name || "";
    el("inProj").value = s.project_name || "";
    el("inBh").value = `${s.borehole || ""} / ${s.depth_m ?? 0}`;
    el("inWn").value = s.wn_pct ?? 20;
    el("inGs").value = s.gs ?? 2.67;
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

    const loads = (s.consolidation && s.consolidation.loads) || [];
    el("tblCons").innerHTML = loads
      .map((p, i) => `<tr><td><input type="number" step="5" data-cn="${i}" data-k="sigma_kpa" value="${p.sigma_kpa}" /></td><td><input type="number" step="0.01" data-cn="${i}" data-k="e" value="${p.e}" /></td></tr>`)
      .join("");
  }

  function collectInputs() {
    const s = state.sample;
    if (!s) return;
    s.name = el("inName").value || s.name;
    s.project_name = el("inProj").value || "";
    s.wn_pct = Number(el("inWn").value) || 0;
    s.gs = Number(el("inGs").value) || 2.67;
    s.pl_values = el("inPlList").value.split(",").map((x) => Number(x.trim())).filter((n) => !Number.isNaN(n) && n > 0);
    if (!s.consolidation) s.consolidation = { loads: [], unloads: [] };
    s.consolidation.sigma_v0_kpa = Number(el("inSigV0").value) || 75;
    s.consolidation.t50_min = Number(el("inT50").value) || 12;

    document.querySelectorAll("[data-sv]").forEach((inp) => { const o = s.sieves[Number(inp.dataset.sv)]; if (o) o[inp.dataset.k] = inp.type === "number" ? Number(inp.value) : inp.value; });
    document.querySelectorAll("[data-ll]").forEach((inp) => { const o = s.ll_points[Number(inp.dataset.ll)]; if (o) o[inp.dataset.k] = Number(inp.value); });
    document.querySelectorAll("[data-pr]").forEach((inp) => { const o = s.proctor_points[Number(inp.dataset.pr)]; if (o) o[inp.dataset.k] = Number(inp.value); });
    document.querySelectorAll("[data-ds]").forEach((inp) => { const o = s.direct_shear[Number(inp.dataset.ds)]; if (o) o[inp.dataset.k] = Number(inp.value); });
    document.querySelectorAll("[data-tx]").forEach((inp) => { const o = s.triaxial_stages[Number(inp.dataset.tx)]; if (o) o[inp.dataset.k] = Number(inp.value); });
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
    const fg = tc();
    const grid = gc();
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
      </svg>
    `;
  }

  function renderResults() {
    const r = state.res;
    if (!r) return;
    const cl = r.classification, att = cl.atterberg, pr = r.proctor, cbr = r.cbr, ds = r.direct_shear, tx = r.triaxial, con = r.consolidation;
    const fg = tc();

    el("kUscs").textContent = cl.uscs;
    el("kAashto").textContent = cl.aashto;
    el("kAtt").textContent = `${att.ll_pct} / ${att.pl_pct} / ${att.pi_pct}`;
    el("kCbr").textContent = `${pr.gamma_d_max_kn_m3} · CBR ${cbr.cbr_95_pct}%`;
    el("kShear").textContent = `${ds.c_kpa} kPa · ${ds.phi_deg}°`;
    el("kCons").textContent = `${con.cc} · OCR ${con.ocr}`;

    el("clSummaryNote").innerHTML = `<strong>${cl.uscs} — ${cl.uscs_name}</strong> · Grava ${cl.gravel_pct}% · Arena ${cl.sand_pct}% · Finos ${cl.fines_pct}% · ${cl.subgrade_rating}`;
    el("lblDvals").textContent = `D60=${cl.d60_mm ?? "-"} · D30=${cl.d30_mm ?? "-"} · D10=${cl.d10_mm ?? "-"} · Cu=${cl.cu ?? "-"} · Cc=${cl.cc ?? "-"}`;

    el("tblCbr").innerHTML = (cbr.specimens || [])
      .map((sp) => `<tr><td class="mono">${sp.blows}</td><td class="mono">${sp.gamma_d_kn_m3}</td><td class="mono">${sp.cbr_01_pct}%</td><td class="mono">${sp.cbr_02_pct}%</td><td class="mono"><strong>${sp.cbr_pct}%</strong></td></tr>`)
      .join("");
    el("cbrNote").innerHTML = `<strong>CBR 95% = ${cbr.cbr_95_pct}%</strong> · CBR 98% = ${cbr.cbr_98_pct}% · Módulo Resiliente estimado <strong>M<sub>r</sub> = ${cbr.mr_95_mpa} MPa</strong> (AASHTO)`;
    el("dsNote").innerHTML = `Envolvente Mohr-Coulomb: <strong>c' = ${ds.c_kpa} kPa</strong> · <strong>φ' = ${ds.phi_deg}°</strong> (R² = ${ds.r2})`;
    el("txNote").innerHTML = `Triaxial ${tx.test_type}: <strong>c' = ${tx.c_eff_kpa} kPa</strong> · <strong>φ' = ${tx.phi_eff_deg}°</strong> (R² = ${tx.r2})`;
    el("consNote").innerHTML = `<strong>C<sub>c</sub> = ${con.cc}</strong> · C<sub>r</sub> = ${con.cr} · σ'<sub>p</sub> = ${con.sigma_p_kpa} kPa · <strong>OCR = ${con.ocr}</strong> (${con.state}) · C<sub>v</sub> = ${con.cv_m2_yr} m²/año`;

    // 1. Granulometría
    const chGrad = chartOf("grad", "chGrad");
    if (chGrad) {
      const svs = [...(state.sample.sieves || [])].filter((x) => x.mm > 0).sort((a, b) => a.mm - b.mm);
      chGrad.setOption({
        textStyle: { color: fg },
        tooltip: { trigger: "axis" },
        grid: { left: 54, right: 20, top: 18, bottom: 42 },
        xAxis: axisCfg("Abertura / Diámetro (mm)", { type: "log", inverse: true, min: 0.001, max: 100 }),
        yAxis: axisCfg("% Pasa", { type: "value", min: 0, max: 100, nameGap: 36 }),
        series: [{ name: "% Pasa", type: "line", smooth: 0.2, data: svs.map((x) => [x.mm, x.pct_pass]), itemStyle: { color: "#145388" }, areaStyle: { color: "rgba(20,83,136,0.14)" } }],
      });
    }

    // 2. Carta de Casagrande
    const chCas = chartOf("cas", "chCasagrande");
    if (chCas) {
      chCas.setOption({
        textStyle: { color: fg },
        tooltip: {},
        grid: { left: 52, right: 18, top: 34, bottom: 40 },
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

    // 3. Curva de Fluidez LL
    const chFl = chartOf("flow", "chFlow");
    if (chFl) {
      const lls = (state.sample.ll_points || []).filter((p) => p.blows > 0);
      let fitLine = [];
      if (lls.length >= 2) {
        const xs = lls.map((p) => Math.log10(p.blows));
        const ys = lls.map((p) => p.w_pct);
        const mx = xs.reduce((a, b) => a + b, 0) / xs.length;
        const my = ys.reduce((a, b) => a + b, 0) / ys.length;
        const den = xs.reduce((a, x) => a + (x - mx) ** 2, 0) || 1;
        const slope = xs.reduce((a, x, i) => a + (x - mx) * (ys[i] - my), 0) / den;
        const ic = my - slope * mx;
        fitLine = [[12, Number((ic + slope * Math.log10(12)).toFixed(2))], [45, Number((ic + slope * Math.log10(45)).toFixed(2))]];
      }
      chFl.setOption({
        textStyle: { color: fg },
        tooltip: {},
        grid: { left: 52, right: 18, top: 30, bottom: 40 },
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

    // 4. Proctor + ZAV
    const chPr = chartOf("pr", "chProctor");
    if (chPr) {
      chPr.setOption({
        textStyle: { color: fg },
        tooltip: { trigger: "axis" },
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

    // 5. CBR vs Densidad
    const chCbr = chartOf("cbr", "chCbr");
    if (chCbr) {
      chCbr.setOption({
        textStyle: { color: fg },
        tooltip: {},
        grid: { left: 54, right: 20, top: 20, bottom: 42 },
        xAxis: axisCfg("Peso unitario seco γd (kN/m³)", { type: "value", scale: true }),
        yAxis: axisCfg("CBR (%)", { type: "value", nameGap: 36 }),
        series: [{ type: "line", smooth: true, symbolSize: 9, data: (cbr.specimens || []).map((p) => [p.gamma_d_kn_m3, p.cbr_pct]), itemStyle: { color: "#145388" } }],
      });
    }

    // 6. Direct Shear
    const chDs = chartOf("ds", "chDs");
    if (chDs) {
      chDs.setOption({
        textStyle: { color: fg },
        tooltip: {},
        grid: { left: 54, right: 20, top: 20, bottom: 42 },
        xAxis: axisCfg("Esfuerzo normal efectivo σ'n (kPa)", { type: "value", min: 0 }),
        yAxis: axisCfg("Resistencia al corte τ pico (kPa)", { type: "value", min: 0, nameGap: 38 }),
        series: [
          { type: "line", showSymbol: false, data: ds.envelope.map((p) => [p.sigma_n_kpa, p.tau_kpa]), itemStyle: { color: "#145388" } },
          { type: "scatter", symbolSize: 11, data: ds.points.map((p) => [p.sigma_n_kpa, p.tau_peak_kpa]), itemStyle: { color: "#dc2626" } },
        ],
      });
    }
    renderMohrSvg(tx);

    // 7. Consolidación
    const chCon = chartOf("con", "chCons");
    if (chCon) {
      chCon.setOption({
        textStyle: { color: fg },
        tooltip: { trigger: "axis" },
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
    const box = el("setResultBox");
    const badge = el("setStateBadge");
    if (!box || !con) return;
    const H = Math.max(0.1, Number(el("inSetH")?.value) || 4.0);
    const dSig = Math.max(0.1, Number(el("inSetDsig")?.value) || 80.0);
    const drainDiv = Number(el("selSetDrain")?.value) || 2;
    const s0 = Math.max(1.0, Number(con.sigma_v0_kpa || state.sample?.sigma_v0_kpa || 60.0));
    const sp = Math.max(s0, Number(con.sigma_p_kpa || s0));
    const sf = s0 + dSig;
    const e0 = Number((con.loads && con.loads[0] && con.loads[0].e) || 1.15);
    const cc = Number(con.cc || 0.3);
    const cr = Number(con.cr || 0.06);
    let dh_m = 0;
    let mode = "";
    if (s0 >= sp * 0.98) {
      dh_m = (cc * H / (1 + e0)) * Math.log10(sf / s0);
      mode = "Normalmente Consolidado (NC)";
    } else if (sf <= sp) {
      dh_m = (cr * H / (1 + e0)) * Math.log10(sf / s0);
      mode = "Sobreconsolidado (σ'v0 + Δσ ≤ σ'p)";
    } else {
      dh_m = (cr * H / (1 + e0)) * Math.log10(sp / s0) + (cc * H / (1 + e0)) * Math.log10(sf / sp);
      mode = "Transición OC → NC (cruza σ'p)";
    }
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

  function download(fmt) {
    if (!state.sid) return;
    window.location.href = `/api/samples/${state.sid}/export/${fmt}`;
  }

  async function init() {
    document.querySelectorAll(".tab-btn").forEach((b) => (b.onclick = () => switchTab(b.dataset.tab)));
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
    ["inSetH", "inSetDsig", "selSetDrain"].forEach((id) => {
      if (el(id)) el(id).addEventListener("input", () => { if (state.res && state.res.consolidation) updateSettlement1D(state.res.consolidation); });
      if (el(id)) el(id).addEventListener("change", () => { if (state.res && state.res.consolidation) updateSettlement1D(state.res.consolidation); });
    });
    document.body.addEventListener("click", (e) => {
      const dSv = e.target.closest("[data-del-sv]");
      if (dSv && state.sample.sieves.length > 2) { collectInputs(); state.sample.sieves.splice(Number(dSv.dataset.delSv), 1); fillTables(); }
      const dPr = e.target.closest("[data-del-pr]");
      if (dPr && state.sample.proctor_points.length > 3) { collectInputs(); state.sample.proctor_points.splice(Number(dPr.dataset.delPr), 1); fillTables(); }
      const dDs = e.target.closest("[data-del-ds]");
      if (dDs && state.sample.direct_shear.length > 2) { collectInputs(); state.sample.direct_shear.splice(Number(dDs.dataset.delDs), 1); fillTables(); }
    });

    const qp = new URLSearchParams(window.location.search);
    if (qp.get("theme") === "dark") document.documentElement.setAttribute("data-theme", "dark");
    await refreshList();
    if (qp.get("tab")) switchTab(qp.get("tab"));
  }

  document.addEventListener("DOMContentLoaded", init);
  return { download, runAnalyze };
})();
