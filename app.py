import streamlit as st
import pandas as pd
import io
import plotly.express as px
from data_manager import load_data, export_data_to_excel, validate_data
from optimizer import solve_model

# Sayfa yapılandırması
st.set_page_config(
    page_title="Tedarik Ağı Optimizasyonu", 
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Temel stil geliştirmeleri (Streamlit native)
st.title("🏭 Tedarik Ağı & Talep Optimizasyonu")
st.markdown("""
Bu araç, girdi olarak sağladığınız kapasite, maliyet, fiyat ve müşteri talep aralıklarını baz alarak 
**maksimum kâr** hedefine ulaşmayı (Doğrusal Programlama) sağlar. **Scipy linprog** kütüphanesi aktif olarak çalışmaktadır.
""")

# Session state initialization
if 'data_dict' not in st.session_state:
    st.session_state.data_dict = load_data(None)

# 3 Ana Sekme (Tabs)
tab1, tab2, tab3 = st.tabs([
    "📊 1. Veri Yönetimi", 
    "⚙️ 2. Optimizasyon Modeli", 
    "📈 3. Sonuçlar ve KPI Raporlama"
])

# ------------- TAB 1: VERİ YÖNETİMİ -------------
with tab1:
    st.header("Veri Yönetimi")
    st.info("Tüm veri tablolarını içerek tek bir Excel yükleyebilir veya aşağıdaki tablolarda doğrudan hücre bazlı düzenleme yapabilirsiniz.")
    
    col_file, col_down = st.columns([2, 1])
    with col_file:
        uploaded_file = st.file_uploader("Şablon hücrelerini barındıran Excel dosyasını yükleyin", type=['xlsx', 'xls'])
        if uploaded_file is not None:
            if st.button("Verileri Yükle (Tablolara Aktar)"):
                try:
                    st.session_state.data_dict = load_data(uploaded_file)
                    st.success("Veriler başarıyla yüklendi!")
                except Exception as e:
                    st.error(f"Yükleme hatası: {str(e)}")
                    
    with col_down:
        st.write("Mevcut Düzenlemeleri İndir")
        excel_data = export_data_to_excel(st.session_state.data_dict)
        st.download_button(
            label="📥 Güncel Değerleri İndir (xlsx)",
            data=excel_data,
            file_name="Gereksinim_Guncel.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            help="Ekranda düzenlediğiniz verileri yedeklemek veya paylaşmak için indirebilirsiniz."
        )

    st.markdown("### Veri Düzenleyicisi")
    st.markdown("Düzenlemek istediğiniz tablonun üzerine tıklayarak satır ekleyebilir / güncelleyebilirsiniz.")
    
    # Her sheet'i bir expander içerisinde st.data_editor ile düzenletmek
    for sheet_name, df in st.session_state.data_dict.items():
        with st.expander(f"📝 {sheet_name.upper()} Tablosu", expanded=False):
            # Değişiklikler anlık olarak session state'e kaydedilir.
            st.session_state.data_dict[sheet_name] = st.data_editor(
                df, 
                num_rows="dynamic", 
                use_container_width=True,
                key=f"editor_{sheet_name}"
            )


# ------------- TAB 2: OPTİMİZASYON -------------
with tab2:
    st.header("Model Çözümü")
    st.write("Verilerinizdeki eksiklikleri tespit edip, optimizasyonu çalıştırabilirsiniz.")
    
    col_opt, col_param = st.columns([3, 1])
    with col_param:
        work_days = st.number_input(
            "Çalışma Günü Sayısı", 
            min_value=1, 
            max_value=365, 
            value=30, 
            step=1,
            help="Fabrika kapasiteleri bu gün sayısı ile çarpılarak toplam aylık/yıllık kapasite kısıtı hesaplanacaktır."
        )

    with col_opt:
        if st.button("Modeli Çöz ve Optimize Et 🚀", type="primary"):
            # Önce doğrulama/validasyon adımı
            with st.spinner("Verileriniz taranıyor, kurallar kontrol ediliyor..."):
                errors = validate_data(st.session_state.data_dict)
                
            if len(errors) > 0:
                st.error("Verilerinizde bütünlük sorunları tespit edildi! Model çözülemiyor:")
                for err in errors:
                    st.warning(f"⚠️ {err}")
                st.info("Lütfen '1. Veri Yönetimi' sekmesine giderek verilerinizi tamamlayın veya güncelleyin.")
            else:
                with st.spinner(f"Matematiksel Model Kuruluyor ve Çözülüyor ({work_days} gün kapasite)..."):
                    result = solve_model(st.session_state.data_dict, work_days=work_days)
                    
                if result["status"] == "success":
                    st.session_state.opt_result = result
                    st.session_state.work_days = work_days
                    st.success("✅ Optimizasyon başarıyla tamamlandı!")
                    st.balloons()
                    st.info("Lütfen sonuçları incelemek için '3. Sonuçlar ve KPI Raporlama' sekmesine geçiniz.")
                else:
                    st.error(f"🚨 Optimizasyon Hatası: {result['message']}")


# ------------- TAB 3: SONUÇLAR VE KPI -------------
with tab3:
    st.header("Sonuçlar ve Metrikler")
    
    if 'opt_result' in st.session_state and st.session_state.opt_result["status"] == "success":
        kpis = st.session_state.opt_result["kpis"].copy()
        plan = st.session_state.opt_result["plan"].copy()
        
        # Para birimi seçimi
        exchange_rates_df = st.session_state.data_dict.get("exchange_rates", pd.DataFrame())
        currencies = ["TL"]
        rates_dict = {"TL": 1.0}
        if not exchange_rates_df.empty and "currency_id" in exchange_rates_df.columns and "rate" in exchange_rates_df.columns:
            for _, row in exchange_rates_df.iterrows():
                if pd.notna(row["currency_id"]) and pd.notna(row["rate"]):
                    curr_val = str(row["currency_id"]).strip().upper()
                    if curr_val and curr_val not in ["NAN", "NONE"]:
                        try:
                            rate_val = float(row["rate"])
                            if rate_val > 0:
                                rates_dict[curr_val] = rate_val
                        except ValueError:
                            pass
                            
        currencies = sorted(list(rates_dict.keys()))
        
        col_curr, _ = st.columns([1, 3])
        with col_curr:
            selected_currency = st.selectbox("Rapor Para Birimi", options=currencies, index=currencies.index("TL") if "TL" in currencies else 0)
            
        conversion_rate = rates_dict.get(selected_currency, 1.0)
        
        for key in ["Total Profit", "Total Revenue", "Total Cost"]:
            if key in kpis:
                kpis[key] = kpis[key] / conversion_rate
                
        currency_cols = ["Birim Fiyat", "Birim Maliyet", "Birim Kar Marjı", "Toplam Kar", "price", "cost", "margin", "total_profit"]
        for col in currency_cols:
            if col in plan.columns:
                plan[col] = plan[col] / conversion_rate
        
        # Üst düzey metrikler (KPIs)
        st.markdown("### Başarı Göstergeleri")
        col1, col2, col3, col4 = st.columns(4)
        
        # Para birimi için formatlama: {:,.2f}
        col1.metric("Toplam Kâr", f"{kpis['Total Profit']:,.2f} {selected_currency}")
        col2.metric("Toplam Üretim (Adet)", f"{kpis['Total Production']:,.2f}")
        col3.metric("Toplam Gelir", f"{kpis['Total Revenue']:,.2f} {selected_currency}")
        col4.metric("Toplam Maliyet", f"{kpis['Total Cost']:,.2f} {selected_currency}")
        
        st.markdown("---")
        
        # Gantt-Benzeri Görsel Rapor
        st.markdown("### 📊 Üretim Çizelgesi (Gantt)")
        if "Ürün" in plan.columns and "Fabrika" in plan.columns and "Gerekli Gün Sayısı" in plan.columns:
            chart_data = plan.groupby(["Fabrika", "Ürün"])["Gerekli Gün Sayısı"].sum().reset_index()
            chart_data = chart_data[chart_data["Gerekli Gün Sayısı"] > 0]
            chart_data.sort_values(by=["Fabrika", "Ürün"], inplace=True)
            
            # Etiket oluşturma
            chart_data["Etiket"] = chart_data["Ürün"] + " " + chart_data["Gerekli Gün Sayısı"].apply(lambda x: f"{x:.1f}".rstrip('0').rstrip('.'))
            
            max_days = st.session_state.get("work_days", 30)
            
            fig = px.bar(
                chart_data,
                x="Gerekli Gün Sayısı",
                y="Fabrika",
                color="Ürün",
                orientation="h",
                text="Etiket",
                labels={"Gerekli Gün Sayısı": "Gün Sayısı", "Fabrika": "Fabrika"},
                height=max(400, len(chart_data["Fabrika"].unique()) * 50)
            )
            
            fig.update_layout(
                barmode="stack",
                showlegend=False,
                xaxis=dict(
                    range=[0, max_days],
                    tickmode='linear',
                    tick0=0,
                    dtick=1
                ),
                yaxis=dict(autorange="reversed")
            )
            
            fig.update_traces(
                textposition="inside",
                textangle=0
            )
            
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("Görsel raporlama için gerekli kolonlar (Ürün, Fabrika, Gerekli Gün Sayısı) bulunamadı.")
            
        st.markdown("---")
        st.markdown("### 🚚 Nihai Üretim ve Dağıtım Planı")
        st.write("Yalnızca üretim ataması ve rotası gerçekleşen eşleşmeler gösterilmektedir.")
        st.dataframe(plan, use_container_width=True)
        
        # Raporu excel olarak dışa aktar
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            plan.to_excel(writer, sheet_name="Maksimum_Kar_Plani", index=False)
        output.seek(0)
        
        st.download_button(
            label="📥 Üretim Planını İndir (Excel)",
            data=output.getvalue(),
            file_name="Optimizasyon_Sonuclari.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary"
        )
        
    else:
        st.info("ℹ️ Henüz optimizasyon yapılmadı veya çözüme ulaşılamadı. Lütfen '2. Optimizasyon Modeli' sekmesinden Modeli Çöz seçeneğini çalıştırın.")
