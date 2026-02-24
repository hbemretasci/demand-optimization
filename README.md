# 🏭 Tedarik Ağı & Talep Optimizasyonu

Bu proje, bir üretim ve tedarik ağındaki kârlılığı **doğrusal programlama (Linear Programming)** kullanarak maksimize etmeyi amaçlayan web tabanlı bir karar destek sistemidir. 

**Kapasiteler, müşteri talepleri, maliyetler ve fiyatları** baz alarak; hangi fabrikanın, hangi ürünü, hangi müşteriye ne kadar satması gerektiğine karar veren optimum üretim planını hesaplar.

---

## 🚀 Öne Çıkan Özellikler

- **Görsel Veri Yönetimi**: Kendi kullandığınız Excel formatında toplu veri yükleyebilme veya arayüz üzerinden doğrudan tablo hücrelerini etkileşimli düzenleyebilme.
- **Doğrusal Programlama (LP)**: `scipy.optimize.linprog` (HiGHS yönergesi) kullanılarak sınırlı kapasite, zorunlu minimum/maksimum talep ve rekabetçi maliyet/fiyat dengeleri altında maksimum kârın hedeflenmesi.
- **Dinamik Raporlama**:
  - Üst düzey KPI'lar (Toplam Kâr, Maliyet, Gelir ve Üretim Miktarı).
  - Fabrikaların günlük doluluk oranlarını planlayan Gantt Çizelgesi (*Plotly*).
- **Excel Çıktısı**: Hazırlanan optimal plan listesini ve analiz raporlarını tek tıkla Excel formatında indirebilme.

---

## 🛠️ Kullanılan Teknolojiler

- **[Streamlit](https://streamlit.io/)**: Etkileşimli web arayüzü ve yönetim paneli.
- **[Pandas](https://pandas.pydata.org/)**: Veri manipülasyonu, birleştirme ve tablo yönetimi.
- **[SciPy](https://scipy.org/)**: Doğrusal programlama tabanlı kısıt optimizasyonu.
- **[Plotly](https://plotly.com/)**: Üretim planını zaman ekseninde görselleştirme.

---

## 📦 Kurulum ve Çalıştırma

Projenin bilgisayarınızda çalışabilmesi için **Python 3.8 veya üzeri** bir sürümün yüklü olması önerilir.

1. Projeyi bilgisayarınıza klonlayın (veya zip olarak indirin):
   ```bash
   git clone https://github.com/emretasci/demand-optimization-project.git
   cd demand-optimization-project
   ```

2. Gerekli Python kütüphanelerini kurun:
   ```bash
   pip install -r requirements.txt
   ```

3. Streamlit uygulamasını başlatın:
   ```bash
   streamlit run app.py
   ```

Tarayıcınızda açılan sekmeden (örn. `http://localhost:8501`) verilerinizi güncelleyerek ya da Excel tablonuzu yükleyerek optimizasyon ağını çalıştırabilirsiniz.
