# PROMPT PARA CLAUDE: AUDITORÍA Y MEJORA DEL PROYECTO "SNIPE SAIL STUDIO"

Actúa como un **Lead Software Engineer y Experto en Ingeniería Naval**. Tienes la tarea de realizar una **auditoría profunda** del proyecto "Snipe Sail Studio" para elevar su calidad técnica, cumplimiento normativo y capacidades de exportación para CFD.

## Contexto del Proyecto
Es un generador paramétrico de velas para la clase Snipe (SCIRA), con previsualización en tiempo real (Streamlit/Plotly) y exportación CAD (CadQuery).

## Archivos Analizados
1. `snipe_geometry.py`: Motor geométrico (B-Splines, lofting).
2. `scira_rules.py`: Validación de reglas 2025.
3. `export_engine.py`: Exportación STEP/STL/IGES.
4. `app.py`: Interfaz de usuario y presets.
5. `tests/`: Suite de pruebas unitarias.

## Objetivos de la Auditoría
Genera un informe detallado que aborde los siguientes puntos críticos:

### 1. Motor Geométrico (snipe_geometry.py)
- **Consistencia de Perfiles**: Evalúa la redundancia entre `SailSection.generate_points` (NACA-style) y `create_section_curve` (B-Spline manual). ¿Cuál ofrece mejor calidad para CFD?
- **Continuidad G2**: Analiza si el actual esquema de lofting garantiza continuidad de curvatura (G2) esencial para flujos laminares en CFD.
- **Broadseaming**: El `BroadseamCalculator` es actualmente un placeholder geométrico. Propón una implementación que simule mejor el ensamblaje de paneles.

### 2. Cumplimiento SCIRA (scira_rules.py)
- **Girths del Jib**: Las medidas de girth para el foque (jib) están "estimadas". Investiga y propone la implementación exacta según el reglamento SCIRA (puntos de medición en el pujamen y baluma).
- **Precisión de Medida**: ¿Se está midiendo el "girth" perpendicularmente al gratil (luff) sobre la superficie 3D o sobre el plano proyectado? Debe ser preciso según reglas de medición de clase.
- **Holgura de Mástil**: Valida la lógica de "MastBandConstraint" con respecto a la regla 6 de 2025.

### 3. Ingeniería de Exportación (export_engine.py)
- **Calidad de Superficie**: El uso de `cq.Solid.makeLoft` sobre cables puede generar artefactos. Sugiere mejoras usando NURBS o `Face.makeFromLoft`.
- **Triangulación STL**: Evalúa la eficiencia de `to_numpy_mesh` frente a la exportación nativa de CadQuery para visualización versus análisis estructural.

### 4. Arquitectura y Stack (app.py)
- **Rendimiento**: Caching de meshes con Plotly. ¿Es óptimo para miles de puntos?
- **UX**: Propón mejoras en la visualización del "Slot Gap" (interacción entre mayor y foque) para que sea una herramienta de decisión aerodinámica, no solo visual.

## Entregable Esperado
Un reporte estructurado en Markdown con:
1. **Critical Issues**: Errores lógicos o de cumplimiento.
2. **Technical Debt**: Refactorización necesaria y redundancias.
3. **Feature Roadmap**: Próximos pasos (análisis de presiones, simulación de tensiones, etc.).
4. **Snippets de Mejora**: Código específico para corregir los puntos más débiles encontrados.

---
**Instrucción Adicional**: Sé implacable con la precisión técnica. El objetivo es que este software pueda ser usado por velerías profesionales (estilo North Sails) para diseño base de velas de competición.
