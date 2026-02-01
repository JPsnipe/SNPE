# Prompt de Implementación - Mejora GUI Snipe Sail Studio

Implementa las mejoras de GUI en app.py para Snipe Sail Studio. Lee el archivo actual primero.

## PARTE 1: PRESERVAR ZOOM 3D

El problema es que cada cambio de slider resetea la cámara 3D. Solución:

1. Al inicio de main() (después de st.set_page_config), añadir:
```python
if 'camera_state' not in st.session_state:
    st.session_state.camera_state = dict(
        eye=dict(x=1.5, y=1.5, z=0.5),
        center=dict(x=0, y=0, z=0),
        up=dict(x=0, y=0, z=1)
    )
```

2. Modificar create_plotly_sail() y create_combined_sail_plot() para aceptar un parámetro camera_state y usarlo:
```python
def create_plotly_sail(sail, colorscale='RdBu', show_wireframe=False, camera_state=None):
    # ... código existente ...
    fig.update_layout(
        scene=dict(
            aspectmode='data',
            xaxis_title='Chord (mm)',
            yaxis_title='Camber (mm)',
            zaxis_title='Height (mm)',
            camera=camera_state if camera_state else dict(eye=dict(x=1.5, y=1.5, z=0.5))
        ),
        # resto igual...
    )
```

3. En st.plotly_chart añadir key único:
```python
st.plotly_chart(fig, use_container_width=True, key="sail_3d_viewer")
```

---

## PARTE 2: REORGANIZAR GUI CON TABS

Reemplazar todo el bloque `with st.sidebar:` (líneas 222-361) por tabs horizontales en el área principal.

Nueva estructura:
```python
# Después del título, ANTES de crear geometría
tab_main, tab_jib, tab_view, tab_export = st.tabs(["Mainsail", "Jib", "View & Slot", "Export"])

with tab_main:
    col_dim, col_shape = st.columns(2)
    with col_dim:
        with st.expander("Dimensions", expanded=True):
            main_luff = st.slider("Luff Length (mm)", min_value=6000, max_value=6477, value=6400, help=f"Max: {SCIRA.MAIN_LUFF_MAX} mm")
            main_foot = st.slider("Foot Length (mm)", min_value=2500, max_value=2743, value=2700, help=f"Max: {SCIRA.MAIN_FOOT_MAX} mm")
            main_leech = st.slider("Leech Length (mm)", min_value=6500, max_value=7010, value=7000, help=f"Max: {SCIRA.MAIN_LEECH_MAX} mm")
    with col_shape:
        with st.expander("Shape", expanded=True):
            main_camber_foot = st.slider("Camber at Foot (%)", min_value=5, max_value=15, value=10) / 100
            main_camber_head = st.slider("Camber at Head (%)", min_value=3, max_value=10, value=6) / 100
            main_draft = st.slider("Draft Position (%)", min_value=30, max_value=50, value=38, help="35% upwind, 45% reaching") / 100
        with st.expander("Twist", expanded=False):
            main_twist = st.slider("Max Twist (deg)", min_value=0, max_value=25, value=15)
            twist_type = st.selectbox("Twist Distribution", ["linear", "helical", "quadratic"])

with tab_jib:
    col_dim, col_shape = st.columns(2)
    with col_dim:
        with st.expander("Dimensions", expanded=True):
            jib_luff = st.slider("Jib Luff (mm)", min_value=3800, max_value=4115, value=4100, help=f"Max: {SCIRA.JIB_LUFF_MAX} mm")
            jib_foot = st.slider("Jib Foot (mm)", min_value=1600, max_value=1829, value=1800, help=f"Max: {SCIRA.JIB_FOOT_MAX} mm")
            jib_leech = st.slider("Jib Leech (mm)", min_value=3700, max_value=3962, value=3950, help=f"Max: {SCIRA.JIB_LEECH_MAX} mm")
    with col_shape:
        with st.expander("Shape", expanded=True):
            jib_camber_foot = st.slider("Jib Camber Foot (%)", min_value=8, max_value=18, value=12) / 100
            jib_camber_head = st.slider("Jib Camber Head (%)", min_value=5, max_value=12, value=8) / 100
            jib_draft = st.slider("Jib Draft Position (%)", min_value=28, max_value=45, value=35) / 100
            jib_twist = st.slider("Jib Max Twist (deg)", min_value=0, max_value=15, value=8)

with tab_view:
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("View Settings")
        sail_view = st.radio("Show", ["Mainsail", "Jib", "Both Sails"], horizontal=True)
        show_wireframe = st.checkbox("Wireframe", value=False)
        colorscale = st.selectbox("Colormap", ["RdBu", "Viridis", "Blues", "Plasma"], index=0)
    with col2:
        st.subheader("Slot Optimization")
        vertical_offset = st.slider("Mainsail Drop (mm)", min_value=0, max_value=200, value=0, help="Lower mainsail to widen slot")
        jib_x_offset = st.slider("Jib Position (mm)", min_value=-1200, max_value=-400, value=-800, help="Jib X offset from mast")

with tab_export:
    st.subheader("Export Geometry")
    export_format = st.selectbox("Format", ["STEP", "STL", "Both"])
    if st.button("Export Geometry", type="primary"):
        if EXPORT_AVAILABLE:
            st.info("Exporting...")
            st.success("Export complete!")
        else:
            st.error("CadQuery not installed. Run: pip install cadquery")
```

---

## PARTE 3: LAYOUT PRINCIPAL MEJORADO

Cambiar proporción de columnas y añadir header con indicador:

```python
# Header con indicador de compliance (después de tabs, antes de geometría)
# Esto va DESPUÉS de crear la geometría y validarla

# Crear geometría primero (código existente líneas 365-393)
# Luego validar
validator = SCIRAValidator()
main_report = validator.full_validation_mainsail(mainsail, main_params)
jib_report = validator.full_validation_jib(jib, jib_params)

# Layout principal con proporción 3:1
col1, col2 = st.columns([3, 1])

with col1:
    st.subheader("3D Preview")
    # Crear plot según vista seleccionada
    if sail_view == "Mainsail":
        fig = create_plotly_sail(mainsail, colorscale, show_wireframe, st.session_state.camera_state)
    elif sail_view == "Jib":
        fig = create_plotly_sail(jib, colorscale, show_wireframe, st.session_state.camera_state)
    else:
        fig = create_combined_sail_plot(mainsail, jib, jib_offset=(jib_x_offset, 0, 0), camera_state=st.session_state.camera_state)

    st.plotly_chart(fig, use_container_width=True, key="sail_3d_viewer")

with col2:
    # Indicador compacto de status
    if main_report.is_legal() and jib_report.is_legal():
        st.success("SCIRA: LEGAL")
    else:
        st.error("SCIRA: CHECK VIOLATIONS")

    with st.expander("Compliance Details", expanded=True):
        display_compliance_compact(main_report, jib_report)

    with st.expander("Mainsail Girths", expanded=False):
        display_girth_gauges(mainsail, main_params)

    with st.expander("Mast Band Status", expanded=False):
        display_band_constraints(main_params.luff_length, vertical_offset)

    with st.expander("Geometry Stats", expanded=False):
        st.metric("Main Sections", len(mainsail.sections))
        st.metric("Jib Sections", len(jib.sections))
        main_X, main_Y, main_Z = mainsail.get_mesh()
        st.metric("Surface Points", main_X.size + jib.get_mesh()[0].size)
```

---

## PARTE 4: NUEVA FUNCIÓN COMPACTA

Añadir después de display_band_constraints() (alrededor de línea 210):

```python
def display_compliance_compact(main_report: ValidationReport, jib_report: ValidationReport) -> None:
    """Display compact compliance status."""
    col1, col2 = st.columns(2)
    with col1:
        if main_report.is_legal():
            st.markdown(":green_circle: **Main OK**")
        else:
            st.markdown(f":red_circle: **Main: {len(main_report.violations)} issues**")
    with col2:
        if jib_report.is_legal():
            st.markdown(":green_circle: **Jib OK**")
        else:
            st.markdown(f":red_circle: **Jib: {len(jib_report.violations)} issues**")

    # Mostrar violaciones si las hay
    all_violations = main_report.violations + jib_report.violations
    if all_violations:
        st.divider()
        for v in all_violations[:3]:
            st.error(f"**{v.rule_id}**: {v.measured_value:.0f} / {v.max_allowed:.0f} mm")
        if len(all_violations) > 3:
            st.caption(f"...y {len(all_violations) - 3} más")
```

---

## VERIFICACIÓN

Después de implementar, ejecutar:
```bash
streamlit run app.py
```

Verificar:
1. Cambiar sliders y que el zoom 3D NO se resetee
2. Todos los 22 parámetros accesibles en los tabs
3. Tabs funcionan correctamente
4. Expanders se colapsan/expanden
5. Validación SCIRA sigue funcionando
6. Botón Export funciona

---

## IMPORTANTE

- NO PERDER FUNCIONALIDAD
- Mantener todos los 22 parámetros
- Mantener la lógica de validación SCIRA intacta
- Mantener las constantes SCIRA (MAIN_LUFF_MAX, etc.)
- Mantener la exportación funcional
