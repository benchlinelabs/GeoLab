# Benchline GeoLab v1.0.0

Software de escritorio de código abierto para **Laboratorio de Suelos, Rocas y Pavimentos** alineado con normas **INVIAS (INV E)** y **ASTM**, con conexión directa hacia **Benchline Slope** y diseño de pavimentos.

---

## Descargas e Instalación Multiplataforma

| Plataforma | Formato | Uso recomendado |
| --- | --- | --- |
| **Windows (Instalador)** | `GeoLab-Setup-1.0.0.exe` | Instalación clásica en `%LOCALAPPDATA%\Programs\GeoLab` |
| **Windows Portable** | `GeoLab-1.0.0-Windows-Portable.zip` | Ejecución directa desde USB o carpeta local (`./data/geolab.db`) |
| **macOS** | `GeoLab-1.0.0-macOS.dmg` / `GeoLab-1.0.0-macOS.zip` | Aplicación nativa macOS (`~/Library/Application Support/Benchline/GeoLab`) |
| **Linux** | `GeoLab-1.0.0-Linux-x64.tar.gz` | Binario portátil Linux (`~/.local/share/benchline-geolab`) |
| **Paquete Python (`pip`)** | `geolab-studio` | `pip install git+https://github.com/benchlinelabs/GeoLab.git` y comando `geolab-app` |

---

## Ensayos Implementados

- **Granulometría y Límites de Atterberg (`INV E-123 / E-125 / E-126 · ASTM D422 / D4318`)**: interpolación semilogarítmica ($D_{10}, D_{30}, D_{60}, C_u, C_c$), ajuste de curva de fluidez ($LL$ a 25 golpes), Carta de Casagrande (Línea A/U) y clasificación automática dual **USCS (`ASTM D2487`) + AASHTO M 145 (Índice de Grupo IG)**.
- **Compactación Proctor y CBR (`INV E-141 / E-142 / E-148 · ASTM D698 / D1557 / D1883`)**: ajuste polinómico de $w_{\text{opt}}$ y $\gamma_{d,\max}$, curva teórica de Cero Vacíos de Aire ($S_r = 100\%$), interpolación de **CBR al 95% y 98%** y estimación de Módulo Resiliente $M_r$.
- **Resistencia al Corte (`INV E-153 / E-154 · ASTM D3080 / D4767`)**: regresión Mohr-Coulomb ($c', \phi', R^2$) para Corte Directo y Triaxial CU/CD/UU con trazado de **Círculos de Mohr efectivos**.
- **Consolidación Unidimensional 1D (`INV E-151 · ASTM D2435`)**: curva $e\text{ vs }\log(\sigma'_v)$, determinación automática de preconsolidación $\sigma'_p$ por método geométrico de Casagrande, $OCR$, $C_c$, $C_r$ y $C_v$.
- **Entregables**: Informe PDF 240 DPI con 4 gráficas científicas, Libro Excel de 5 hojas con fórmulas vivas (`=`, `SLOPE`, `INTERCEPT`, `LOG10`), respaldo `.geolab` y puente directo **Material JSON para Benchline Slope**.

---

## Licencia

Distribuido bajo licencia **MIT** ([LICENSE](LICENSE)).
