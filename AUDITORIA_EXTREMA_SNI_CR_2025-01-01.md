# AUDITORÍA EXTREMA — Precisión de reglas y dimensiones (Snipe / SCIRA)

**Fecha:** 2026-02-04  
**Objetivo:** auditar (sin modificar código) que **todas las medidas relevantes** del proyecto sean fieles a las **reglas oficiales Snipe** y señalar desviaciones, ambigüedades y piezas no implementadas.  
**Fuente primaria (repo):** `SNI_CR_2025-01-01.pdf` (Effective date: **2025-01-01**, 35 páginas).

---

## 0) Resumen ejecutivo (P0)

1) **Los máximos oficiales de velas en el PDF no coinciden con los usados por el proyecto.**  
   - En el PDF (G.3.2 / G.4.2, pág. 24) aparecen máximos (mm) que **no existen** en el código actual (o son distintos).
2) **El cálculo actual de “girth/width” en el código usa *arc length* (longitud de arco)** (`SailLoft.get_girth_at_height`), lo cual cambia el criterio de legalidad. Con camber>0, el arco > cuerda.  
   - Evidencia numérica: en el jib por defecto, **cuerda ≈ 1024.48 mm** (≤ 1025) pero **arco ≈ 1053.72 mm** (> 1025).
3) **`leech_length` (main y jib) NO se usa para generar geometría**; solo se valida como número. Por tanto, hoy el sistema **no puede garantizar** el cumplimiento real de límites de leech del PDF.
4) **Posicionamiento del aparejo/hull (mast_from_bow, forestay) está desalineado con el PDF** en varias capas (backend, frontend, hull model, rig params).

Resultado: con el PDF `SNI_CR_2025-01-01.pdf` como verdad, el estado actual es **no auditable como “fiel”** sin corregir datos + método de medición + “single source of truth”.

---

## 1) Fuentes y alcance

### 1.1 Fuente oficial usada
- `SNI_CR_2025-01-01.pdf` (SCIRA Snipe Class Rules, effective 2025-01-01).

### 1.2 Limitación importante
- Las figuras del apéndice **H1 (HULL DIMENSIONS)** y **H.6 (SAILS)** (págs. 25 y 33) son **imagen** (sin texto extraíble).  
  Sin OCR/revisión manual, algunas definiciones de método de medición (“cómo exactamente medir widths/girths”) quedan **parcialmente inferidas**.

---

## 2) Extracto de dimensiones oficiales (texto extraíble del PDF)

### 2.1 Rig / Spars — Sección F (págs. 20–22)

**F.3.1 (pág. 20):** “mast datum point” = proyección de la **sheer** sobre el mástil.  

**F.3.4 DIMENSIONS (pág. 21):**
- **From heel point to upper point:** **max 6499 mm**
- **Mainsail luff mast distance:** **max 5112 mm**
- **Standing rigging & jib halyard rigging point above heel point:** **min 4860 mm**, **max 4962 mm**
- **Transverse dimension at upper point:** **min 32 mm**
- **From mast centre of gravity to upper point:** **max 3588 mm**

**F.4.2 DIMENSIONS (pág. 21):**
- **Outer point distance (boom): max 2559 mm**
- **Total length from aft edge of mast spar: max 2642 mm**

**F.5.2 DIMENSIONS (pág. 22):**
- **Whiskerpole length: max 2642 mm**

**F.6.2 DIMENSIONS (pág. 22):**
- **Forestay diameter: min 2.5 mm**

### 2.2 Hull / Deck fitting positions — Sección D (págs. 16–18)

**D.2.3 DIMENSIONS (pág. 16):**
- **Vertical distance (⊥ to sheer) from bottom of mast step to mast datum point:** **min 390 mm**, **max 400 mm**

**D.3.1 FITTINGS (pág. 17):**
- Forestay fitting (fore hole): **279–330 mm aft hull datum point** (// baseline), y **≤ 45 mm above sheer line**
- Shroud anchorages: **1778–1981 mm aft hull datum point**, y **≤ 102 mm inside sheer line**

**D.3.2 DIMENSIONS (pág. 17):**
- Mast spar hole at deck from hull datum point: **1494–1748 mm**

### 2.3 Sails — Sección G (págs. 23–24)

**G.3.1 (pág. 23):**
- Máximo **3** bolsillos de sables en mainsail.
- Longitud interna del bolsillo: no más de **batten_length + 38 mm**.

**G.3.2 DIMENSIONS (Main) (pág. 24) — “All dimensions are maximums…”**
- **Top Width:** 185 mm  
- **Three-Quarter Width:** 1059 mm  
- **Half Width:** 1755 mm  
- **Quarter Width:** 2245 mm  
- **Leech Length:** 5400 mm  
- **Top batten:** 457 mm  
- **Centre batten:** 686 mm  
- **Lower batten:** 610 mm  
- **Flutter patch:** 215 mm

**G.4.2 DIMENSIONS (Jib) (pág. 24) — “All dimensions are maximums…”**
- **Top Width:** 30 mm  
- **Upper Luff Point:** 155 mm  
- **Upper Leech Point:** 155 mm  
- **Distance between Upper Luff Point and Upper Leech Point:** 115 mm  
- **Half Width:** 1025 mm  
- **Luff Length:** 3770 mm  
- **Leech Length:** 3545 mm  
- **Foot Length:** 2006 mm  
- **Foot Median:** 3725 mm  
- **Flutter patch:** 215 mm

---

## 3) Auditoría del repo vs el PDF (hallazgos)

### 3.1 “Tabla verdad” — constantes de velas (SCIRAConstants) vs PDF

Fuente de constantes actuales: `scira_rules.py` (`SCIRAConstants`).

| Magnitud | PDF (mm) | Código actual (mm) | Delta | Estado |
|---|---:|---:|---:|---|
| Main Top Width (MGT) | 185 | 185 | 0 | OK |
| Main Three-Quarter Width (≈ MGU) | 1059 | 1035 | -24 | **INCORRECTO (muy restrictivo)** |
| Main Half Width (≈ MGM) | 1755 | 1800 | +45 | **INCORRECTO (permite ilegal)** |
| Main Quarter Width (≈ MGL) | 2245 | 2400 | +155 | **INCORRECTO (permite ilegal)** |
| Main Leech Length | 5400 | 5900 | +500 | **INCORRECTO (permite ilegal)** |
| Jib Luff Length | 3770 | 4115 | +345 | **INCORRECTO (permite ilegal)** |
| Jib Leech Length | 3545 | 3962 | +417 | **INCORRECTO (permite ilegal)** |
| Jib Foot Length | 2006 | 1829 | -177 | **INCORRECTO (rechaza legal)** |
| Jib Half Width (JGM) | 1025 | 1025 | 0 | OK |
| Jib Top Width | 30 | (no existe) | — | **NO IMPLEMENTADO** |

Impacto inmediato:
- Con estos valores, el validador puede **aceptar geometría ilegal** (p.ej. quarter width main y leech main) y/o **rechazar velas legales** (jib foot).

### 3.2 Método de medición: arco vs cuerda (CRÍTICO)

**En el PDF se habla de “Width”** (G.3.2 / G.4.2). El proyecto implementa girths como:
- `snipe_geometry.py`: `SailLoft.get_girth_at_height()` = **suma de distancias entre puntos** (longitud de arco sobre la sección camberizada).

**Evidencia numérica (código actual, jib por defecto):**
- Sección ~0.5 (altura):  
  - **Cuerda (distancia directa luff↔leech): ~1024.48 mm** (legal vs 1025)  
  - **Arco (integración sobre curva): ~1053.72 mm** (ilegal vs 1025)

Conclusión:
- Si el “width” oficial es cuerda (lo más habitual en mediciones de vela plana), el método actual **falsea la legalidad** y obliga a velas artificialmente más estrechas.
- Además, la función `_interpolate_chord()` usa una “compensación 2.66*camber²” para adaptar cuerda→arco: esto **no está respaldado** por el PDF (y depende críticamente del método real de medición que está en H.6 como imagen).

### 3.3 Geometría vs parámetros: `leech_length` no gobierna la forma

En `snipe_geometry.py`:
- `MainsailParameters.leech_length` y `JibParameters.leech_length` **no se usan** en la generación (`rg` sólo los encuentra en dataclasses/validación).

Impacto:
- Aunque el validador compare contra un máximo, **la geometría exportada puede tener otro leech real**.
- Hoy no es posible declarar “cumple leech length 5400/3545” sin implementar medición real del leech + control paramétrico.

### 3.4 Posicionamiento del aparejo (forestay/mast_from_bow) desalineado con D.3.*

El PDF fija rangos desde **Hull Datum Point**:
- Forestay fitting: 279–330 mm aft (D.3.1, pág. 17)
- Mast hole at deck: 1494–1748 mm aft (D.3.2, pág. 17)

Esto implica que la distancia forestay↔mast (en X, con origen en mast) debería estar aproximadamente en:
- **X ∈ [-1469, -1164] mm** (forestay por delante del mast)

En el repo:
- `RigParameters.forestay_deck_point = (-1850, 0, 450)` (`snipe_geometry.py`)  
- `SCIRA.FORESTAY_DECK_X = -1850` (`scira_rules.py`)  
- `SnipeHullParameters.mast_from_bow = 1900` (`snipe_geometry.py`)  
- `Viewport.tsx` usa `MAST_FROM_BOW = 1900` (frontend)

Hallazgo:
- El valor **-1850 mm** no cuadra con los rangos del PDF (D.3.1/D.3.2).  
  Esto afecta la **posición relativa** main↔jib (overlap, ángulos, slot, visualización).

### 3.5 Inconsistencias internas del repo (datos “SCIRA” múltiples y contradictorios)

Ejemplos (no exhaustivo):
- `SCIRA_MEASUREMENTS.md` afirma luff/foot/leech **6477/2743/7010** y mast-from-bow **1900** (no aparecen como tales en el texto del PDF; en G.3.2/G.4.2 aparecen otros valores).
- `tests/test_compliance.py` sigue esperando valores antiguos (y además usa luff_length=6400mm, incompatible con band gap 5112).
- `desktop/backend/api/routes/geometry.py` tiene presets con luff=6400 y foot=2700, y un preset “scira_max” con `foot_length=2738` (fuera del boom outer point max 2559 del PDF).
- `audit_scira_geometry.py` no comprueba girths; por eso da “PASS” donde `SCIRAValidator.full_validation_*` marca ilegal.

---

## 4) Baseline reproducible (sin tocar código)

### 4.1 Auditoría existente
- `python audit_scira_geometry.py`  
  - **No cubre girths**, por eso no detecta que el main/jib por defecto fallan “width/girth” en el validador.

### 4.2 Validación real del engine (actual)
- `SCIRAValidator.full_validation_mainsail(...)` con `MainsailParameters()` → **ilegal** (por MGT/MGM/MGL en arco).  
- `SCIRAValidator.full_validation_jib(...)` con `JibParameters()` → **ilegal** (por JIB_FOOT y JGM en arco).

### 4.3 Tests
- `pytest -q` falla por dependencia no incluida: `hypothesis` (tests/test_cognitive_optimizer.py).  
- `pytest -q -p no:cacheprovider tests/test_compliance.py` falla: el test espera constantes que ya no coinciden (y/o no coinciden con el PDF).

---

## 5) Plan de corrección (sin ejecutar cambios en este turno)

### P0 — Legalidad / fidelidad al PDF (bloqueante)
1) **Adoptar `SNI_CR_2025-01-01.pdf` como “single source of truth”** (y borrar/etiquetar como obsoletas fuentes internas que lo contradicen).  
2) **Actualizar límites de velas a los del PDF (G.3.2/G.4.2, pág. 24):**
   - Main widths: **185 / 1059 / 1755 / 2245**, leech **5400**
   - Jib: top width **30**, half width **1025**, luff **3770**, leech **3545**, foot **2006**
   - Batten lengths: **457/686/610** y regla de bolsillo `+38 mm` (G.3.1/G.3.2)
3) **Reemplazar el criterio “arc length” por “cuerda”** (si H.6 confirma que “Width” se mide como cuerda).  
   - Ajustar también `_interpolate_chord()` para que no use compensación basada en camber si las anchuras oficiales son planas.
4) **Hacer que `leech_length` sea real**: o bien (a) eliminarlo como input y medir leech desde geometría, o bien (b) usarlo para gobernar la planform/roach y garantizar `Leech Length` del PDF.
5) **Arreglar rig/hull positioning contra D.3.1/D.3.2**:
   - Normalizar “Hull Datum Point” vs “MDP” vs “bow tip”.
   - Ajustar `forestay_deck_point.x` a un rango consistente (≈ -1164..-1469 mm) o documentar el offset exacto si se usa otra referencia.
   - Corregir `mast_from_bow=1900` (backend/frontend/hull) hacia un valor dentro de 1494–1748 o parametrizar por rango.

### P1 — Consistencia repo / calidad de verificación
6) Eliminar duplicación de constantes: **una sola fuente** (p.ej. `scira_rules.py`) y el resto consume.  
7) Actualizar presets / ejemplos (backend/frontend) para que estén dentro de límites reales.  
8) Actualizar tests para que verifiquen contra el PDF (ideal: test que parsea el PDF y compara constantes).  
9) Completar `audit_scira_geometry.py` para incluir girths/widths y reportar según el método oficial.

### P2 — Cierre de huecos por figuras (H1/H6) y handbook
10) Revisar manualmente (o con OCR) H1/H6 y/o incorporar el **Measurement Handbook** para método de medición exacto y tolerancias reales.

---

## 6) Checklist de validación final (cuando se apliquen correcciones)

- Extraer automáticamente del PDF (texto) las tablas F.3.4, F.4.2, G.3.2, G.4.2 y validar que las constantes coinciden.
- Validar que:
  - Main widths @ quarter/half/three-quarter y top width ≤ máximos del PDF.
  - Main leech length medida desde geometría ≤ 5400.
  - Jib top width/upper points/half width y longitudes ≤ máximos del PDF.
  - `forestay_deck_point` y `mast_from_bow` coherentes con D.3.*.

