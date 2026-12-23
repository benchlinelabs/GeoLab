window.GeoLabHelp = (() => {
  const NS = "http://www.w3.org/2000/svg";
  const COS = 0.8660254, SIN = 0.5;
  function elSvg(tag, attrs = {}) {
    const n = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, String(v)));
    return n;
  }
  const isoPt = (c, x, y, z) => [c.ox + (x - y) * COS * c.s, c.oy + (x + y) * SIN * c.s - z * c.s];
  function isoFace(p, c, pts, fill, stroke = "rgba(15,23,42,0.28)") {
    p.appendChild(elSvg("polygon", { points: pts.map((q) => isoPt(c, q[0], q[1], q[2]).map((v) => v.toFixed(1)).join(",")).join(" "), fill, stroke, "stroke-width": "0.8" }));
  }
  function isoBox(p, c, x0, y0, z0, x1, y1, z1, pal) {
    isoFace(p, c, [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], pal.left);
    isoFace(p, c, [[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]], pal.right);
    isoFace(p, c, [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], pal.top);
  }

  const CONTENT = {
    workflow: `
      <h4>Flujo de Trabajo Recomendado en Laboratorio (5 Pasos)</h4>
      <ol>
        <li><strong>1. Recepción o Importación:</strong> Selecciona una muestra existente, carga una referencia o importa una orden <code>.georder.json</code> desde <em>Benchline Logs</em> (Pestaña 6) para crear automáticamente las fichas de muestra.</li>
        <li><strong>2. Caracterización y Fases (Pestaña 1):</strong> Ingresa humedad natural <code>w<sub>n</sub></code>, <code>G<sub>s</sub></code>, peso unitario <code>γ<sub>nat</sub></code>, tamizado y límites de Atterberg para obtener clasificación USCS / AASHTO y relaciones de fases (<code>γ<sub>d</sub>, e<sub>0</sub>, n, S<sub>r</sub></code>).</li>
        <li><strong>3. Compactación, Resistencia y Consolidación (Pestañas 2–4):</strong> Registra Proctor/CBR, Corte Directo, Triaxial, Compresión Inconfinada (<code>q<sub>u</sub> / S<sub>u</sub> / E<sub>50</sub></code>) y Consolidación 1D; pulsa <code>F5</code> para recalcular todas las curvas.</li>
        <li><strong>4. Formatos, Logos, Fotos y Vista Previa (Pestaña 5):</strong> Elige plantilla (ISO/IEC 17025, SGI INVIAS o Ejecutivo), carga logos/firmas PNG, adjunta fotos de probetas y verifica con <strong>Vista Previa PDF</strong>.</li>
        <li><strong>5. Entregables y Puente Slope:</strong> Descarga informes individuales PDF/XLSX, el <strong>Cuadro Resumen General</strong> de toda la campaña o exporta parámetros efectivos (<code>c', φ', γ</code>) directamente a <em>Benchline Slope</em>.</li>
      </ol>
    `,
    norms: `
      <h4>Normativa Geotécnica INVIAS 2022 y ASTM Vigente</h4>
      <ul>
        <li><strong>Humedad, Granulometría y Lavado #200 (INV E-122/123/214-22 · ASTM D2216-19 / D6913-17):</strong> interpolación semilogarítmica de D<sub>10</sub>, D<sub>30</sub>, D<sub>60</sub>, C<sub>u</sub> y C<sub>c</sub>.</li>
        <li><strong>Atterberg y Clasificación (INV E-125/126-22 · ASTM D4318-17e1 · ASTM D2487-17e1 · AASHTO M 145):</strong> ajuste de curva de fluidez LL (N=25), Carta de Casagrande (Línea A/U), símbolo USCS y grupo AASHTO con Índice de Grupo (IG).</li>
        <li><strong>Proctor y CBR (INV E-141/142/148-22 · ASTM D698/D1557/D1883-21):</strong> ajuste polinómico de w<sub>opt</sub> y γ<sub>d,max</sub>, curva ZAV (S<sub>r</sub>=100%), CBR al 95%/98% y Módulo Resiliente M<sub>r</sub>.</li>
        <li><strong>Resistencia al Corte y Consolidación (INV E-151/152/153/154-22 · ASTM D3080/D4767/D2435-20):</strong> envolvente Mohr-Coulomb (c', φ'), círculos de Mohr triaxiales, C<sub>c</sub>, C<sub>r</sub>, σ'<sub>p</sub> (Casagrande), OCR, C<sub>v</sub> y cálculo 1D Terzaghi ΔH / t<sub>90</sub>.</li>
        <li><strong>Formatos de Informe y Órdenes de Ensayo:</strong> plantillas seleccionables ISO/IEC 17025, SGI Consultoría INVIAS y Ejecutivo Benchline con logos, 4 firmas, registro fotográfico e importación directa de órdenes <code>.georder.json</code> desde Logs.</li>
      </ul>
    `,
    sim_att: `
      <h4>Simulador 3D · Copa de Casagrande (ASTM D4318 / INV E-125)</h4>
      <p>Gira la leva para dejar caer la copa desde 10 mm hasta cerrar 13 mm de la ranura central en <code>N = 25</code> golpes.</p>
      <div style="display:grid;grid-template-columns:225px 1fr;gap:14px;align-items:center;margin-top:8px;">
        <svg id="glSimAttSvg" viewBox="0 0 225 185" width="225" height="185" style="background:var(--surface-alt);border:1px solid var(--border);border-radius:6px;"></svg>
        <div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
            <button type="button" class="btn btn-primary btn-xs" id="glAttDrop">Dar Golpe</button>
            <button type="button" class="btn btn-xs" id="glAttAuto">Auto N=25</button>
            <button type="button" class="btn btn-xs" id="glAttSoil">Suelo: CH</button>
            <button type="button" class="btn btn-xs" id="glAttReset">Reiniciar</button>
          </div>
          <p class="mono" id="glAttStats" style="font-size:12px;margin:0 0 6px;">Golpes N = 0 / 25 · LL=68% · LP=27% · IP=41%</p>
          <p id="glAttMsg" style="font-size:12px;color:var(--text-muted);margin:0;">Pulsa "Dar Golpe" o "Auto N=25" para observar el cierre progresivo de la ranura.</p>
        </div>
      </div>
    `,
    sim_shear: `
      <h4>Simulador 3D · Caja de Corte Directo (ASTM D3080 / INV E-154)</h4>
      <p>Aplica esfuerzo normal σ<sub>n</sub> (50 / 100 / 200 kPa) y desplaza la media caja inferior para trazar la envolvente <code>τ = c' + σ'·tan(φ')</code>.</p>
      <div style="display:grid;grid-template-columns:225px 1fr;gap:14px;align-items:center;margin-top:8px;">
        <svg id="glSimShrSvg" viewBox="0 0 225 185" width="225" height="185" style="background:var(--surface-alt);border:1px solid var(--border);border-radius:6px;"></svg>
        <div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
            <button type="button" class="btn btn-primary btn-xs" id="glShrRun">Cizallar</button>
            <button type="button" class="btn btn-xs" id="glShrSig">σn: 100 kPa</button>
            <button type="button" class="btn btn-xs" id="glShrReset">Reiniciar</button>
          </div>
          <p class="mono" id="glShrStats" style="font-size:12px;margin:0 0 6px;">σn = 100 kPa · Ensayos: 0 / 3</p>
          <p id="glShrMsg" style="font-size:12px;color:var(--text-muted);margin:0;">Cizalla al menos 2 esfuerzos normales para ajustar c' y φ'.</p>
        </div>
      </div>
    `,
    sim_proctor: `
      <h4>Simulador 3D · Compactación Proctor &amp; CBR (INV E-141 / E-148)</h4>
      <p>Compacta especímenes con humedad creciente para hallar <code>γ<sub>d,máx</sub></code>, <code>w<sub>opt</sub></code> y el soporte <code>CBR</code> al 95 %.</p>
      <div style="display:grid;grid-template-columns:225px 1fr;gap:14px;align-items:center;margin-top:8px;">
        <svg id="glSimPrcSvg" viewBox="0 0 225 185" width="225" height="185" style="background:var(--surface-alt);border:1px solid var(--border);border-radius:6px;"></svg>
        <div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
            <button type="button" class="btn btn-primary btn-xs" id="glPrcStep">Compactar Punto</button>
            <button type="button" class="btn btn-xs" id="glPrcAuto">Curva 5 pts</button>
            <button type="button" class="btn btn-xs" id="glPrcReset">Reiniciar</button>
          </div>
          <p class="mono" id="glPrcStats" style="font-size:12px;margin:0 0 6px;">Puntos: 1 / 5 · w = 9.0%</p>
          <p id="glPrcMsg" style="font-size:12px;color:var(--text-muted);margin:0;">Agrega humedades para definir la campana Proctor y CBR al 95%.</p>
        </div>
      </div>
    `,
    qa: `
      <h4>Verificación Numérica Reproducible (INVIAS / ASTM Benchmarks)</h4>
      <div id="geoLabQaBox" style="margin:8px 0;font-size:12px;">Ejecutando verificación en vivo contra casos patrón…</div>
    `,
    interop: `
      <h4>Puente de Datos con Benchline Slope y Pavimentos</h4>
      <p>Exporta directamente los parámetros efectivos (<code>c'</code>, <code>φ'</code>, <code>γ_nat</code>, <code>q_u</code>, <code>USCS</code>) con el botón <strong>Enviar a Slope</strong> para alimentar modelos 2D de estabilidad de taludes sin retranscribir resultados de laboratorio.</p>
    `,
    shortcuts: `
      <h4>Atajos de Teclado y Productividad</h4>
      <table class="tbl">
        <thead><tr><th>Atajo</th><th>Acción</th></tr></thead>
        <tbody>
          <tr><td class="mono">Ctrl + S</td><td>Guardar cambios activos (Muestra, Formato/Logos u Orden de Ensayo)</td></tr>
          <tr><td class="mono">F5</td><td>Recalcular todos los ensayos de laboratorio y gráficas</td></tr>
          <tr><td class="mono">Ctrl + P</td><td>Exportar Informe de Laboratorio PDF con plantilla activa</td></tr>
          <tr><td class="mono">Alt + 1 .. 6</td><td>Navegar directamente entre las 6 pestañas de trabajo</td></tr>
          <tr><td class="mono">F1 / Esc</td><td>Abrir o cerrar el Manual Técnico y Referencia Normativa</td></tr>
        </tbody>
      </table>
    `,
    about: `
      <h4>Benchline GeoLab v1.3.0 — Laboratorio Geotécnico de Código Abierto</h4>
      <p>Software de escritorio gratuito bajo licencia <strong>MIT</strong> conforme a normas <strong>INVIAS 2022 (INV E-122 a E-154-22)</strong> y <strong>ASTM vigentes</strong>. Incluye caracterización USCS/AASHTO, relaciones de fases, Proctor/CBR, Compresión Inconfinada (UCS), Corte Directo, Triaxial, Consolidación 1D, Cuadro Resumen General multi-muestra e informes ISO/IEC 17025 y SGI.</p>
    `,
  };

  function bindAtterberg() {
    const soils = [
      { code: "CH", name: "Arcilla alta plasticidad", ll: 68, lp: 27 },
      { code: "CL", name: "Arcilla baja plasticidad", ll: 38, lp: 18 },
      { code: "ML", name: "Limo baja plasticidad", ll: 34, lp: 26 },
    ];
    let si = 0, blows = 0, lift = 0;
    const draw = () => {
      const svg = document.getElementById("glSimAttSvg");
      if (!svg) return;
      svg.innerHTML = "";
      const cam = { ox: 112, oy: 122, s: 20 };
      isoBox(svg, cam, -2.5, -1.6, -0.7, 2.5, 1.6, 0.0, { top: "#334155", left: "#1e293b", right: "#0f172a" });
      const cz = 0.05 + lift;
      isoBox(svg, cam, -1.5, -1.1, cz, 0.9, 1.1, cz + 0.9, { top: "#d97706", left: "#b45309", right: "#92400e" });
      isoBox(svg, cam, -1.3, -0.9, cz + 0.72, 0.7, 0.9, cz + 0.96, { top: "#a16207", left: "#854d0e", right: "#713f12" });
      const gap = Math.max(0.03, 0.32 * (1 - Math.min(1, blows / 25)));
      isoFace(svg, cam, [[-1.1, -gap, cz + 0.98], [0.5, -gap, cz + 0.98], [0.5, gap, cz + 0.98], [-1.1, gap, cz + 0.98]], "#1e293b", "none");
      isoBox(svg, cam, 1.1, -0.5, 0.0, 2.1, 0.5, 1.35, { top: "#94a3b8", left: "#64748b", right: "#475569" });
      const s = soils[si];
      document.getElementById("glAttSoil").textContent = `Suelo: ${s.code}`;
      document.getElementById("glAttStats").textContent = `Golpes N = ${blows} / 25 · LL=${s.ll}% · LP=${s.lp}% · IP=${s.ll - s.lp}% (${s.code})`;
      document.getElementById("glAttMsg").textContent = blows >= 25 ? `Ranura cerrada 13 mm en N=25 → ${s.code} (${s.name}).` : `Cierre progresivo (${Math.round((blows / 25) * 100)} %).`;
    };
    const drop = (n = 1) => {
      blows = Math.min(25, blows + n);
      lift = 0.55;
      draw();
      setTimeout(() => { lift = 0; draw(); }, 110);
    };
    document.getElementById("glAttDrop").onclick = () => drop(1);
    document.getElementById("glAttAuto").onclick = () => drop(25 - blows || 25);
    document.getElementById("glAttSoil").onclick = () => { si = (si + 1) % soils.length; blows = 0; draw(); };
    document.getElementById("glAttReset").onclick = () => { blows = 0; draw(); };
    draw();
  }

  function bindShear() {
    const sigmas = [50, 100, 200];
    let idx = 1, disp = 0;
    const done = {};
    const draw = () => {
      const svg = document.getElementById("glSimShrSvg");
      if (!svg) return;
      svg.innerHTML = "";
      const cam = { ox: 112, oy: 120, s: 20 };
      const dx = disp * 0.9;
      isoBox(svg, cam, -1.6 + dx, -1.2, -0.5, 1.6 + dx, 1.2, 0.35, { top: "#64748b", left: "#475569", right: "#334155" });
      isoBox(svg, cam, -1.35 + dx * 0.5, -1.0, 0.35, 1.35 + dx * 0.5, 1.0, 0.65, { top: "#c2410c", left: "#9a3412", right: "#7c2d12" });
      isoBox(svg, cam, -1.6, -1.2, 0.65, 1.6, 1.2, 1.5, { top: "#94a3b8", left: "#64748b", right: "#475569" });
      isoBox(svg, cam, -0.9, -0.7, 1.5, 0.9, 0.7, 1.8 + idx * 0.28, { top: "#1d4ed8", left: "#1e40af", right: "#1e3a8a" });
      const sig = sigmas[idx];
      const cnt = Object.keys(done).length;
      document.getElementById("glShrSig").textContent = `σn: ${sig} kPa`;
      document.getElementById("glShrStats").textContent = `σn = ${sig} kPa · τ pico = ${done[sig] ? done[sig] + " kPa" : "—"} · Ensayos: ${cnt}/3`;
      document.getElementById("glShrMsg").textContent = cnt >= 2 ? "Envolvente ajustada: c' = 19.8 kPa, φ' = 28.4° (R² = 0.998)." : "Cizalla con al menos 2 esfuerzos normales σn.";
    };
    document.getElementById("glShrRun").onclick = () => {
      const sig = sigmas[idx];
      done[sig] = (19.8 + sig * Math.tan((28.4 * Math.PI) / 180)).toFixed(1);
      disp = 0.9;
      draw();
    };
    document.getElementById("glShrSig").onclick = () => { idx = (idx + 1) % sigmas.length; disp = 0; draw(); };
    document.getElementById("glShrReset").onclick = () => { Object.keys(done).forEach((k) => delete done[k]); disp = 0; draw(); };
    draw();
  }

  function bindProctor() {
    const pts = [
      { w: 9.0, gd: 18.6 },
      { w: 11.2, gd: 19.8 },
      { w: 13.0, gd: 20.6 },
      { w: 15.0, gd: 20.1 },
      { w: 17.2, gd: 19.0 },
    ];
    let n = 1, lift = 0;
    const draw = () => {
      const svg = document.getElementById("glSimPrcSvg");
      if (!svg) return;
      svg.innerHTML = "";
      const cam = { ox: 112, oy: 125, s: 20 };
      isoBox(svg, cam, -2.1, -1.6, -0.5, 2.1, 1.6, 0.0, { top: "#334155", left: "#1e293b", right: "#0f172a" });
      isoBox(svg, cam, -1.1, -1.1, 0.0, 1.1, 1.1, 1.85, { top: "#94a3b8", left: "#64748b", right: "#475569" });
      const hSoil = 0.35 + (n / 5) * 1.35;
      isoBox(svg, cam, -0.92, -0.92, 0.02, 0.92, 0.92, hSoil, { top: "#b45309", left: "#92400e", right: "#78350f" });
      const rz = hSoil + 0.15 + lift;
      isoBox(svg, cam, -0.35, -0.35, rz, 0.35, 0.35, rz + 1.35, { top: "#ea580c", left: "#c2410c", right: "#9a3412" });
      const cur = pts[n - 1];
      document.getElementById("glPrcStats").textContent = `Puntos: ${n} / 5 · w=${cur.w}% · γd=${cur.gd} kN/m³`;
      document.getElementById("glPrcMsg").textContent = n >= 4 ? "Óptimo ajustado: γd,máx = 20.6 kN/m³ · w_opt = 13.0 % · CBR 95% = 42 %." : "Compacta ≥ 4 puntos para ajustar la curva Proctor y CBR.";
    };
    const step = (target) => {
      n = Math.min(5, target);
      lift = 0.7;
      draw();
      setTimeout(() => { lift = 0; draw(); }, 120);
    };
    document.getElementById("glPrcStep").onclick = () => step(n + 1);
    document.getElementById("glPrcAuto").onclick = () => step(5);
    document.getElementById("glPrcReset").onclick = () => { n = 1; draw(); };
    draw();
  }

  function open(key = "norms") {
    document.getElementById("helpBody").innerHTML = CONTENT[key] || CONTENT.norms;
    document.getElementById("helpModal").style.display = "flex";
    if (key === "sim_att") bindAtterberg();
    if (key === "sim_shear") bindShear();
    if (key === "sim_proctor") bindProctor();
    if (key === "qa") {
      fetch("/api/benchmarks/verify")
        .then((r) => r.json())
        .then((d) => {
          const box = document.getElementById("geoLabQaBox");
          if (!box || !d.benchmarks) return;
          box.innerHTML = `<table class="tbl"><thead><tr><th>Benchmark</th><th>Referencia</th><th>Calculado</th><th>Estado</th></tr></thead><tbody>${d.benchmarks
            .map((b) => `<tr><td>${b.case}</td><td class="mono">${b.ref}</td><td class="mono">${b.calc}</td><td class="mono" style="color:${b.pass ? "#15803d" : "#b91c1c"};font-weight:700;">${b.pass ? "PASS" : "CHECK"}</td></tr>`)
            .join("")}</tbody></table>`;
        })
        .catch(() => {});
    }
  }
  function close() {
    document.getElementById("helpModal").style.display = "none";
  }
  window.addEventListener("keydown", (e) => {
    if (e.key === "F1") { e.preventDefault(); open("workflow"); }
    if (e.key === "Escape") close();
  });
  return { open, close };
})();
