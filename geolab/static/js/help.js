window.GeoLabHelp = (() => {
  const CONTENT = {
    norms: `
      <h4>Normativa Geotécnica e INVIAS Cubierta</h4>
      <ul>
        <li><strong>Granulometría (INV E-123 / ASTM D422):</strong> interpolación semilogarítmica de D<sub>10</sub>, D<sub>30</sub>, D<sub>60</sub>, C<sub>u</sub> y C<sub>c</sub>.</li>
        <li><strong>Atterberg y Clasificación (INV E-125/126 · ASTM D2487 · AASHTO M 145):</strong> ajuste de curva de fluidez LL (N=25), Carta de Casagrande (Línea A/U), símbolo USCS y grupo AASHTO con Índice de Grupo (IG).</li>
        <li><strong>Proctor y CBR (INV E-141/142/148):</strong> ajuste polinómico de w<sub>opt</sub> y γ<sub>d,max</sub>, curva ZAV (S<sub>r</sub>=100%), CBR al 95%/98% y Módulo Resiliente M<sub>r</sub>.</li>
        <li><strong>Resistencia al Corte y Consolidación (INV E-151/153/154 · ASTM D3080/D4767/D2435):</strong> envolvente Mohr-Coulomb (c', φ'), círculos de Mohr triaxiales, C<sub>c</sub>, C<sub>r</sub>, σ'<sub>p</sub> (Casagrande), OCR y C<sub>v</sub>.</li>
      </ul>
    `,
    qa: `
      <h4>Verificación Numérica Reproducible (INVIAS / ASTM Benchmarks)</h4>
      <div id="geoLabQaBox" style="margin:8px 0;font-size:12px;">Ejecutando verificación en vivo contra casos patrón…</div>
    `,
    interop: `
      <h4>Puente de Datos con Benchline Slope y Pavimentos</h4>
      <p>Exporta directamente los parámetros efectivos (<code>c'</code>, <code>φ'</code>, <code>γ_nat</code>, <code>USCS</code>) con el botón <strong>Enviar a Slope</strong> para alimentar modelos 2D de estabilidad de taludes sin retranscribir resultados de laboratorio.</p>
    `,
  };
  function open(key = "norms") {
    document.getElementById("helpBody").innerHTML = CONTENT[key] || CONTENT.norms;
    document.getElementById("helpModal").style.display = "flex";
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
  window.addEventListener("keydown", (e) => { if (e.key === "F1") { e.preventDefault(); open("norms"); } });
  return { open, close };
})();
