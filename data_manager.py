import pandas as pd
import io

# ADIM 1: Gerekli kütüphanelerin import edilmesi ve Excel/CSV yükleme/indirme fonksiyonlarının yazılması.

def get_empty_templates():
    """Varsayılan boş veri çerçevelerini (şablonları) oluşturur."""
    return {
        "products": pd.DataFrame(columns=["product_id", "product_name"]),
        "customers": pd.DataFrame(columns=["customer_id", "customer_name"]),
        "factories": pd.DataFrame(columns=["factory_id", "factory_name"]),
        "price": pd.DataFrame(columns=["product_id", "customer_id", "price"]),
        "cost": pd.DataFrame(columns=["product_id", "factory_id", "cost"]),
        "capacity": pd.DataFrame(columns=["product_id", "factory_id", "capacity"]),
        "demand": pd.DataFrame(columns=["product_id", "customer_id", "min_demand", "max_demand"])
    }

def load_data(uploaded_file):
    """Kullanıcı tarafından yüklenen Excel dosyasını okuyup sözlük olarak döndürür."""
    if uploaded_file is None:
        return get_empty_templates()
    
    try:
        # Tüm sheetleri oku
        xls = pd.read_excel(uploaded_file, sheet_name=None)
        
        # Beklenen şablonlarla eşleştir, eksik olanlar için boş DataFrame ata
        templates = get_empty_templates()
        for key in templates.keys():
            if key in xls:
                # Veriyi string'e veya sayıya dönüştürürken sorun yaşamamak için temel temizlik yapılabilir
                templates[key] = xls[key].copy()
            
        return templates
    except Exception as e:
        raise ValueError(f"Dosya okuma hatası: {str(e)}")

def export_data_to_excel(data_dict):
    """DataFrameleri memory üzerinde excel formatına dönüştürüp bytestream döndürür."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        for sheet_name, df in data_dict.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
    
    output.seek(0)
    return output.getvalue()


def validate_data(data_dict):
    """
    Veri setindeki eksiklikleri tespit eder.
    Hatalar veya uyarılar içeren bir liste döndürür. Boş dönerse hata yoktur.
    """
    errors = []
    
    products = data_dict.get("products", pd.DataFrame())
    customers = data_dict.get("customers", pd.DataFrame())
    factories = data_dict.get("factories", pd.DataFrame())
    price = data_dict.get("price", pd.DataFrame())
    cost = data_dict.get("cost", pd.DataFrame())
    capacity = data_dict.get("capacity", pd.DataFrame())
    demand = data_dict.get("demand", pd.DataFrame())
    
    if products.empty:
        errors.append("Products tablosu boş! Ürün tanımlanmamış.")
        return errors
    
    product_ids = set(products["product_id"].dropna().unique())
    customer_ids = set(customers["customer_id"].dropna().unique())
    factory_ids = set(factories["factory_id"].dropna().unique())
    
    # Null Değer Kontrolleri (Sadece temel sütunlar için)
    for name, df in data_dict.items():
        if df.isnull().values.any():
            errors.append(f"{name.capitalize()} tablosunda boş (null/NaN) hücreler bulunuyor. Lütfen temizleyin.")

    # Ürün bazlı eşleşme ve eksik tanım kontrolleri
    for p_id in product_ids:
        # Fiyat kontrolü
        if p_id not in price["product_id"].values:
            errors.append(f"Ürün '{p_id}' için fiyat (price) tanımı bulunamadı! Lütfen price.csv veya sekmesinde tanımlayın.")
            
        # Maliyet kontrolü
        if p_id not in cost["product_id"].values:
            errors.append(f"Ürün '{p_id}' için maliyet (cost) tanımı bulunamadı!")
            
        # Kapasite kontrolü
        if p_id not in capacity["product_id"].values:
            errors.append(f"Ürün '{p_id}' için kapasite tanımı bulunamadı!")
            
        # Talep kontrolü (Talebi kısıtlandırılmamış ürün)
        if p_id not in demand["product_id"].values:
            errors.append(f"Ürün '{p_id}' için talep kısıtı tanımlanmamış!")

    # Min/Max Talep tutarlılığı ve negatif değer kontrolleri
    if not demand.empty and "min_demand" in demand.columns and "max_demand" in demand.columns:
        invalid_demands = demand[demand["min_demand"] > demand["max_demand"]]
        if not invalid_demands.empty:
            errors.append(f"Talep (demand) tablosunda 'min_demand' > 'max_demand' olan geçersiz satırlar var.")
            
        negative_demands = demand[(demand["min_demand"] < 0) | (demand["max_demand"] < 0)]
        if not negative_demands.empty:
            errors.append(f"Talep (demand) tablosunda negatif değerler bulunamaz.")

    if not capacity.empty and "capacity" in capacity.columns:
        if (capacity["capacity"] < 0).any():
             errors.append("Kapasite tablosunda negatif kapasite değeri bulunamaz.")

    if not price.empty and "price" in price.columns:
        if (price["price"] < 0).any():
             errors.append("Fiyat tablosunda negatif fiyat bulunamaz.")

    if not cost.empty and "cost" in cost.columns:
        if (cost["cost"] < 0).any():
             errors.append("Maliyet tablosunda negatif maliyet bulunamaz.")
             
    # Referans bütünlüğü kontrolleri (Var olmayan fabrika veya müşteriye atama yapılmış mı?)
    if not price.empty and not set(price["customer_id"].dropna().unique()).issubset(customer_ids):
        errors.append("Fiyat tablosunda Customers listesinde olmayan müşteri ID'leri kullanılmış.")
        
    if not demand.empty and not set(demand["customer_id"].dropna().unique()).issubset(customer_ids):
        errors.append("Talep tablosunda Customers listesinde olmayan müşteri ID'leri kullanılmış.")
        
    if not cost.empty and not set(cost["factory_id"].dropna().unique()).issubset(factory_ids):
        errors.append("Maliyet tablosunda Factories listesinde olmayan fabrika ID'leri kullanılmış.")
        
    if not capacity.empty and not set(capacity["factory_id"].dropna().unique()).issubset(factory_ids):
        errors.append("Kapasite tablosunda Factories listesinde olmayan fabrika ID'leri kullanılmış.")

    return errors
