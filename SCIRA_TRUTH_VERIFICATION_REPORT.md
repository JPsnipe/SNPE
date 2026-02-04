# SCIRA TRUTH VERIFICATION REPORT
## Verificación de Veracidad contra Fuentes Oficiales

**Date:** February 4, 2026
**Agents:** 8 parallel verification agents
**Sources:** Official SCIRA, World Sailing, snipe.org

---

## EXECUTIVE SUMMARY: CRITICAL FINDINGS

La verificación contra fuentes oficiales ha revelado que **VARIOS VALORES ASUMIDOS SON INCORRECTOS**:

| Hallazgo | Severidad | Impacto |
|----------|-----------|---------|
| MAIN_LUFF_MAX = 6477 NO existe en SCIRA | **CRÍTICO** | Valor inventado |
| Girth se mide como CUERDA, no como ARCO | **CRÍTICO** | Cálculo geométrico incorrecto |
| JG_MID = 1025mm oficial, NO 1500mm | **CRÍTICO** | Valor 46% más alto |
| MAX_BATTEN_LENGTH = 800mm (2013+), no 762mm | **ALTO** | Regla desactualizada |
| Mast from bow = 1524mm oficial, no 1900mm | **ALTO** | Error de 376mm |
| UPPER_BAND = 6109mm o 6499mm, no 6112mm | **MEDIO** | Diferencia de 3-387mm |

---

## PART 1: MAINSAIL DIMENSIONS

### MAIN_LUFF_MAX = 6477mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ❌ **NO VERIFICADO - VALOR PROBABLEMENTE INCORRECTO** |
| **Hallazgo** | Las reglas SCIRA NO especifican un luff máximo de 6477mm |
| **Realidad** | El luff está limitado por el BAND GAP de **5112mm** |
| **Cita oficial** | "Mainsail luff and foot need not be measured, as the limiting dimensions are checked on the mast and boom" |

**IMPLICACIÓN:** El valor 6477mm parece ser un ERROR. El límite real efectivo es **5112mm** (band gap).

### MAIN_FOOT_MAX = 2743mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ❌ **INCORRECTO** |
| **Hallazgo** | El boom band está a **2559mm** desde el mástil |
| **Cita oficial** | "Boom outer point: 2559mm minimum from mast" |

**IMPLICACIÓN:** El foot máximo real es ~**2559mm**, no 2743mm.

### MAIN_LEECH_MAX = 7010mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ⚠️ **NO VERIFICADO** |
| **Hallazgo** | No encontré referencia directa a este valor |
| **Nota** | El leech es una dimensión derivada geométricamente |

---

## PART 2: MAINSAIL GIRTHS (CRÍTICO)

### MGT = 185mm (Headboard)

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ✅ **VERIFICADO** |
| **Cita oficial** | "The maximum dimension across the top of the mainsail shall be 185mm maximum" |

### MGU = 1035mm (Upper Girth)

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ⚠️ **NO VERIFICADO DIRECTAMENTE** |
| **Nota** | No encontré confirmación explícita del valor 1035mm |

### MGM = 1800mm (Mid Girth)

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ⚠️ **POSIBLE ERROR** |
| **Hallazgo** | Encontré referencia a **1791mm** para velas pre-2000 |

### MGL = 2400mm (Lower Girth)

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ⚠️ **NO VERIFICADO DIRECTAMENTE** |

---

## PART 3: JIB DIMENSIONS

### JIB_FOOT_MAX = 1829mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ⚠️ **NO VERIFICADO DIRECTAMENTE** |
| **Nota** | Necesita confirmación con PDF oficial |

### JG_MID_MAX (Mid Girth del Jib)

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ❌ **CRÍTICO - VALOR INCORRECTO** |
| **Valor en código** | 1500mm |
| **Valor oficial encontrado** | **1025mm** (+/- 25mm tolerancia) |
| **Diferencia** | 475mm (46% más alto) |
| **Fuente** | SCIRA General Restrictions |

**IMPLICACIÓN CRÍTICA:** El código permite jibs con mid-girth 46% más grande de lo legal.

---

## PART 4: MAST BANDS

### UPPER_BAND_MDP_MAX = 6112mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ⚠️ **LIGERAMENTE INCORRECTO** |
| **Valor oficial pre-2001** | **6109mm** (diferencia de 3mm) |
| **Valor oficial post-2001** | **6499mm** desde heel point |

### MAST_BAND_GAP_MAX = 5112mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ✅ **VERIFICADO** |
| **Cita oficial** | "Maximum distance between bands: 5112mm (16' 9 1/4")" |

### LOWER_BAND_MDP_MIN = 410mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ⚠️ **NO ES UNA MEDIDA OFICIAL DIRECTA** |
| **Hallazgo** | La posición de la banda inferior se define por su distancia desde la superior |

---

## PART 5: BATTENS

### MAX_BATTENS = 3

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ✅ **VERIFICADO** |

### MAX_BATTEN_LENGTH = 762mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ❌ **DESACTUALIZADO** |
| **Valor oficial (2013+)** | **800mm** para lower y middle batten pockets |
| **Full-top batten** | **PERMITIDO** desde 2013 |

### Battens en Jib

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ✅ **VERIFICADO** |
| **Cita oficial** | "No battens whatsoever are allowed in the jib" |

---

## PART 6: HULL DIMENSIONS

### LOA = 4720mm (15'6")

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ✅ **VERIFICADO** |
| **Fuentes** | Wikipedia, Sailboatdata, SCIRA official |

### Beam = 1520mm (5'0")

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ✅ **VERIFICADO** |

### Mast from Bow = 1900mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ❌ **NO VERIFICADO - DISCREPANCIA** |
| **Valor oficial histórico** | **1524mm** (60 pulgadas) |
| **Diferencia** | 376mm |
| **Nota** | La regla de 60" fue eliminada por ser difícil de medir |

---

## PART 7: MEASUREMENT TOLERANCE

### MEASUREMENT_TOLERANCE = ±5mm

| Aspecto | Resultado |
|---------|-----------|
| **Estado** | ⚠️ **NO ES UN VALOR OFICIAL DE SCIRA** |
| **Hallazgo** | SCIRA establece que los máximos son ABSOLUTOS |
| **Cita oficial** | "Sails that exceed dimensions on any side are NOT allowable" |
| **Uso correcto** | Como zona de advertencia, NO como tolerancia para exceder |

---

## PART 8: MÉTODO DE MEDICIÓN DE GIRTHS (CRÍTICO)

### ¿Cómo se miden los girths?

| Aspecto | Implementación Actual | Método OFICIAL |
|---------|----------------------|----------------|
| **Dirección** | Sección horizontal | **Perpendicular al LUFF** |
| **Tipo de medida** | Arc length (arco) | **CUERDA (línea recta)** |
| **Puntos** | % altura desde foot | **% del LEECH** (7/8, 3/4, 1/2, 1/4) |

### ❌ PROBLEMA CRÍTICO EN EL CÓDIGO

El código actual (`snipe_geometry.py` líneas 853-877) calcula:
```python
# INCORRECTO - calcula arc length
arc_length = np.sum(np.sqrt(np.sum(diffs**2, axis=1)))
```

**Método oficial (cita):**
> "Measure the girth from the leech fold point to the nearest point of the luff"

El girth es una **CUERDA** (distancia perpendicular desde leech hasta luff), **NO** un arco.

---

## TABLA RESUMEN DE VERACIDAD

| Valor | En Código | Oficial SCIRA | Estado |
|-------|-----------|---------------|--------|
| MAIN_LUFF_MAX | 6477mm | ~5112mm (band gap) | ❌ INCORRECTO |
| MAIN_FOOT_MAX | 2743mm | ~2559mm (boom band) | ❌ INCORRECTO |
| MAIN_LEECH_MAX | 7010mm | No especificado | ⚠️ NO VERIFICADO |
| MGT_MAX | 185mm | 185mm | ✅ CORRECTO |
| MGU_MAX | 1035mm | No confirmado | ⚠️ PENDIENTE |
| MGM_MAX | 1800mm | ~1791mm (pre-2000) | ⚠️ POSIBLE ERROR |
| MGL_MAX | 2400mm | No confirmado | ⚠️ PENDIENTE |
| JIB_LUFF_MAX | 4115mm | No confirmado | ⚠️ PENDIENTE |
| JIB_FOOT_MAX | 1829mm | No confirmado | ⚠️ PENDIENTE |
| JIB_LEECH_MAX | 3962mm | No confirmado | ⚠️ PENDIENTE |
| JG_MID_MAX | 1500mm | **1025mm** | ❌ CRÍTICO |
| JG_UPPER_MAX | 1200mm | No especificado | ⚠️ PENDIENTE |
| UPPER_BAND | 6112mm | 6109mm/6499mm | ⚠️ REVISAR |
| BAND_GAP | 5112mm | 5112mm | ✅ CORRECTO |
| MAX_BATTENS | 3 | 3 | ✅ CORRECTO |
| MAX_BATTEN_LEN | 762mm | **800mm** (2013+) | ❌ DESACTUALIZADO |
| LOA | 4720mm | 4720mm | ✅ CORRECTO |
| Beam | 1520mm | 1520mm | ✅ CORRECTO |
| Mast from bow | 1900mm | ~1524mm | ❌ INCORRECTO |
| Girth method | Arc length | **Chord** | ❌ CRÍTICO |

---

## RECOMENDACIONES URGENTES

### P0 - CRÍTICO (Afecta legalidad)

1. **Corregir JG_MID_MAX**: 1500mm → **1025mm**
2. **Revisar método de cálculo de girth**: Arc → Chord (perpendicular al luff)
3. **Investigar MAIN_LUFF_MAX**: Posiblemente debería ser 5112mm, no 6477mm

### P1 - ALTO (Reglas desactualizadas)

4. **Actualizar MAX_BATTEN_LENGTH**: 762mm → **800mm**
5. **Agregar soporte para full-top batten** (legal desde 2013)
6. **Corregir MAIN_FOOT_MAX**: 2743mm → **2559mm**

### P2 - MEDIO (Ajustes finos)

7. **Revisar UPPER_BAND**: 6112mm vs 6109mm/6499mm según año del barco
8. **Documentar** que la tolerancia de 5mm NO permite exceder máximos

### P3 - VERIFICACIÓN MANUAL NECESARIA

9. **Descargar PDF oficial** del Measurement Handbook 2025
10. **Verificar** MGU, MGM, MGL, dimensiones del jib con documento oficial

---

## FUENTES CONSULTADAS

### Oficiales SCIRA
- https://www.snipe.org/class-rules/
- https://www.snipe.org/wp-content/uploads/2025/09/SNI_CR_2025-01-01.pdf
- https://snipetonight.org/2025/02/04/2025-snipe-class-measurement-handbook/
- https://www.snipe.org/images/2020/Handbook_2020_A4_15apr20.pdf

### World Sailing
- https://www.sailing.org/document/class-rules-snipe/
- https://www.sailing.org/tools/documents/SnipeCR20182020-%5B23628%5D.pdf
- https://www.sailing.org/tools/documents/EquipmentRulesofSailing20212024-%5B26661%5D.pdf

### Secundarias
- https://sailboatdata.com/sailboat/snipe/
- https://en.wikipedia.org/wiki/Snipe_(dinghy)
- http://joecoopersailing.com/full-length-battens-2a-girths/
- https://bullseyesailing.org/girth.htm

---

## CONCLUSIÓN

**Nivel de confianza en valores actuales: 45%**

Varios valores clave del código **NO están verificados** o son **demostrablemente incorrectos** según las fuentes oficiales. Se recomienda:

1. **Obtener el PDF oficial** del SCIRA Measurement Handbook 2025
2. **Contactar a un medidor oficial de SCIRA** para confirmar valores dudosos
3. **Revisar el método de cálculo de girth** (posiblemente incorrecto fundamentalmente)

La buena noticia es que la **arquitectura geométrica** (transformaciones, B-splines, continuidad) está bien implementada. El problema son los **datos de entrada** (constantes SCIRA).
