import streamlit as st
import pandas as pd
import time
import io
from datetime import datetime

# Page Config
st.set_page_config(
    page_title="StockMaster Python",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
    <style>
    .stApp {
        background-color: #0e1117;
        color: #fafafa;
    }
    .metric-card {
        background-color: #262730;
        border: 1px solid #464b5d;
        padding: 20px;
        border-radius: 10px;
    }
    </style>
    """, unsafe_allow_html=True)

# --- Helper Functions ---
def load_data(file):
    try:
        df = pd.read_excel(file)
        return df
    except Exception as e:
        st.error(f"Error al leer el archivo: {e}")
        return None

def normalize_columns(df):
    cols = {c: c.lower().strip() for c in df.columns}
    cat_col = next((c for c, l in cols.items() if 'cat' in l or 'grupo' in l or 'tipo' in l), None)
    name_col = next((c for c, l in cols.items() if 'mat' in l or 'desc' in l or 'nombre' in l), None)
    stock_col = next((c for c, l in cols.items() if 'stock' in l or 'cant' in l or 'qty' in l), None)
    
    if not name_col:
        st.warning("No se pudo identificar la columna de Nombre del Material.")
        return None
        
    rename_map = {name_col: 'Material'}
    if cat_col: rename_map[cat_col] = 'Categoría'
    if stock_col: rename_map[stock_col] = 'Stock'
    
    df = df.rename(columns=rename_map)
    
    if 'Categoría' not in df.columns: df['Categoría'] = 'General'
    if 'Stock' not in df.columns: df['Stock'] = 0
    
    # Ensure Stock is numeric
    df['Stock'] = pd.to_numeric(df['Stock'], errors='coerce').fillna(0).astype(int)
    
    # Initialize Date and Client columns if not exists
    if 'Fecha Última Actualización' not in df.columns:
        df['Fecha Última Actualización'] = '-'
    if 'Cliente' not in df.columns:
        df['Cliente'] = '-'
    
    return df

def to_excel(df):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Stock Actualizado')
    processed_data = output.getvalue()
    return processed_data

# --- Session State Initialization ---
if 'df' not in st.session_state:
    st.session_state.df = None
if 'remito' not in st.session_state:
    st.session_state.remito = []
if 'file_processed' not in st.session_state:
    st.session_state.file_processed = False
if 'download_ready' not in st.session_state:
    st.session_state.download_ready = False

# --- Sidebar ---
with st.sidebar:
    st.header("📂 Cargar Datos")
    uploaded_file = st.file_uploader("Sube tu Excel (.xlsx)", type=['xlsx', 'xls'], key="file_uploader")
    
    if uploaded_file and not st.session_state.file_processed:
        raw_df = load_data(uploaded_file)
        if raw_df is not None:
            processed_df = normalize_columns(raw_df)
            if processed_df is not None:
                st.session_state.df = processed_df
                st.session_state.file_processed = True
                st.session_state.download_ready = False
                st.success("¡Archivo cargado correctamente!")
                st.rerun()

    if st.session_state.file_processed:
        if st.button("🔄 Reiniciar / Cargar Nuevo"):
            st.session_state.df = None
            st.session_state.remito = []
            st.session_state.file_processed = False
            st.session_state.download_ready = False
            st.rerun()

# --- Main App ---
st.title("📦 StockMaster")

if st.session_state.df is not None:
    tab1, tab2 = st.tabs(["📊 Inventario", "📝 Cargar Remito"])

    # --- TAB 1: INVENTARIO ---
    with tab1:
        df = st.session_state.df
        
        # Metrics
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Materiales", len(df))
        col2.metric("Stock Total", int(df['Stock'].sum()))
        low_stock = len(df[df['Stock'] < 10])
        col3.metric("Stock Bajo", low_stock, delta=-low_stock if low_stock > 0 else 0, delta_color="inverse")
        
        st.divider()
        
        # TOP 10 - Últimos Materiales Actualizados
        st.subheader("🔥 Top 10 - Últimos Materiales Ingresados")
        
        # Filter only items with valid dates (not '-')
        df_with_dates = df[df['Fecha Última Actualización'] != '-'].copy()
        
        if len(df_with_dates) > 0:
            # Sort by date descending and take top 10
            df_with_dates['Fecha_Sort'] = pd.to_datetime(df_with_dates['Fecha Última Actualización'], errors='coerce')
            top10 = df_with_dates.sort_values('Fecha_Sort', ascending=False).head(10)
            
            # Display as cards
            for idx, row in top10.iterrows():
                col_a, col_b, col_c, col_d = st.columns([3, 1, 2, 2])
                with col_a:
                    st.markdown(f"**{row['Material']}**")
                with col_b:
                    st.caption(f"Stock: {row['Stock']}")
                with col_c:
                    st.caption(f"Cliente: {row['Cliente']}")
                with col_d:
                    st.caption(f"📅 {row['Fecha Última Actualización']}")
            st.divider()
        else:
            st.info("No hay materiales con fechas de actualización aún.")
            st.divider()
        
        # Filters
        c1, c2 = st.columns([2, 1])
        search = c1.text_input("🔍 Buscar material...", "")
        categories = ["Todos"] + list(df['Categoría'].unique())
        selected_cat = c2.selectbox("Categoría", categories)
        
        # Filtering Logic
        filtered_df = df.copy()
        if selected_cat != "Todos":
            filtered_df = filtered_df[filtered_df['Categoría'] == selected_cat]
        if search:
            filtered_df = filtered_df[filtered_df['Material'].astype(str).str.contains(search, case=False)]
            
        # Display
        st.dataframe(
            filtered_df,
            column_config={
                "Stock": st.column_config.ProgressColumn(
                    "Stock",
                    help="Nivel de stock actual",
                    format="%d",
                    min_value=0,
                    max_value=int(df['Stock'].max()) if df['Stock'].max() > 0 else 100,
                ),
                "Fecha Última Actualización": st.column_config.TextColumn(
                    "Última Entrada",
                    help="Fecha de la última actualización de stock"
                ),
                "Cliente": st.column_config.TextColumn(
                    "Cliente",
                    help="Cliente que proporcionó el material"
                )
            },
            use_container_width=True,
            hide_index=True
        )

    # --- TAB 2: CARGAR REMITO ---
    with tab2:
        st.header("Entrada de Mercadería")
        
        # Download Section (Persistent)
        if st.session_state.download_ready:
            st.success("¡Stock actualizado correctamente!")
            excel_data = to_excel(st.session_state.df)
            st.download_button(
                label="📥 Descargar Excel Actualizado",
                data=excel_data,
                file_name=f"stock_actualizado_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
            if st.button("Cerrar y Continuar"):
                st.session_state.download_ready = False
                st.rerun()
            st.divider()

        st.info("Agrega materiales al remito y confirma para actualizar el stock.")
        
        # Input Form
        c1, c2, c3, c4 = st.columns([3, 1, 2, 1])
        
        # Material Selector (Autocomplete)
        material_list = st.session_state.df['Material'].unique().tolist()
        selected_material = c1.selectbox("Seleccionar Material", material_list)
        
        qty = c2.number_input("Cantidad", min_value=1, value=1)
        
        cliente = c3.text_input("Cliente", placeholder="Nombre del cliente")
        
        if c4.button("➕ Agregar", use_container_width=True):
            if cliente.strip() == "":
                st.warning("Por favor ingresa el nombre del cliente.")
            else:
                st.session_state.remito.append({
                    "Material": selected_material,
                    "Cantidad": qty,
                    "Cliente": cliente
                })
                st.success(f"Agregado: {selected_material} (+{qty}) - Cliente: {cliente}")
        
        st.divider()
        
        # Remito Preview
        if st.session_state.remito:
            st.subheader("📋 Items en Remito")
            remito_df = pd.DataFrame(st.session_state.remito)
            st.dataframe(remito_df, use_container_width=True)
            
            if st.button("🗑️ Limpiar Lista"):
                st.session_state.remito = []
                st.rerun()
            
            st.markdown("### Finalizar")
            if st.button("✅ Procesar Remito y Actualizar Stock", type="primary"):
                # Update Logic
                current_time = datetime.now().strftime('%Y-%m-%d %H:%M')
                
                for item in st.session_state.remito:
                    mat_name = item['Material']
                    qty_add = item['Cantidad']
                    cliente_name = item['Cliente']
                    
                    # Find index
                    idx = st.session_state.df.index[st.session_state.df['Material'] == mat_name].tolist()
                    if idx:
                        st.session_state.df.at[idx[0], 'Stock'] += qty_add
                        st.session_state.df.at[idx[0], 'Fecha Última Actualización'] = current_time
                        st.session_state.df.at[idx[0], 'Cliente'] = cliente_name
                
                st.session_state.remito = [] # Clear remito
                st.session_state.download_ready = True # Enable download button
                st.rerun()
        else:
            st.caption("La lista de remito está vacía.")

else:
    st.markdown("""
    <div style='text-align: center; padding: 50px; color: #666;'>
        <h3>👋 Bienvenido a StockMaster</h3>
        <p>Sube tu archivo Excel en el menú lateral para comenzar.</p>
    </div>
    """, unsafe_allow_html=True)
