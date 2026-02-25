import pandas as pd
import numpy as np
from scipy.optimize import linprog

def solve_model(data_dict, work_days=30):
    """
    Pandas dataframelerini alarak "linprog" modeli kurar ve çözer.
    Karar değişkeni X_pfc: p ürünü, f fabrikasında üretilir, c müşterisine gönderilir.
    """
    products = data_dict["products"]
    customers = data_dict["customers"]
    factories = data_dict["factories"]
    price = data_dict["price"]
    cost = data_dict["cost"]
    capacity = data_dict["capacity"]
    demand = data_dict["demand"]
    exchange_rates = data_dict.get("exchange_rates", pd.DataFrame())
    
    if any(df.empty for df in [price, cost, capacity, demand]):
        return {"status": "error", "message": "Gerekli veriler (Fiyat, Maliyet, Kapasite veya Talep) eksik. Lüften önce verileri yükleyin veya tablolara girin."}

    # Döviz kurlarını çek (TL bazı)
    rates_dict = {"TL": 1.0}
    if not exchange_rates.empty and "currency_id" in exchange_rates.columns and "rate" in exchange_rates.columns:
        for _, row in exchange_rates.iterrows():
            if pd.notna(row["currency_id"]) and pd.notna(row["rate"]):
                curr_val = str(row["currency_id"]).strip().upper()
                if curr_val and curr_val not in ["NAN", "NONE"]:
                    try:
                        rate_val = float(row["rate"])
                        if rate_val > 0:
                            rates_dict[curr_val] = rate_val
                    except ValueError:
                        pass

    # price ve cost verilerini TL'ye dönüştür
    price_tl = price.copy()
    if "currency_id" not in price_tl.columns:
        price_tl["currency_id"] = "TL"
    price_tl["price"] = price_tl.apply(lambda row: row["price"] * rates_dict.get(str(row["currency_id"]).strip().upper(), 1.0), axis=1)

    cost_tl = cost.copy()
    if "currency_id" not in cost_tl.columns:
        cost_tl["currency_id"] = "TL"
    cost_tl["cost"] = cost_tl.apply(lambda row: row["cost"] * rates_dict.get(str(row["currency_id"]).strip().upper(), 1.0), axis=1)

    # Karar değişkenlerini belirlemek için verileri ürün bazlı bileştir
    # Her bir mümkün rota (product, factory, customer)
    demand_price = pd.merge(demand, price_tl, on=["product_id", "customer_id"], how="inner")
    cost_capacity = pd.merge(cost_tl, capacity, on=["product_id", "factory_id"], how="inner")

    # Bütün pfc (Ürün, Fabrika, Müşteri) kombinasyonları
    df_var = pd.merge(cost_capacity, demand_price, on="product_id", how="inner")
    
    num_vars = len(df_var)
    if num_vars == 0:
        return {"status": "error", "message": "Model değişkeni oluşturulamadı. Ürün id'leri tablolarda birbiriyle eşleşmiyor mu?"}

    # Kâr (Profit) = Fiyat (Price) - Maliyet (Cost)
    df_var["margin"] = df_var["price"] - df_var["cost"]

    # Amaç Fonksiyonu Katsayıları (c)
    # linprog minimizasyon yaptığı için amaç fonksiyonunu -1 ile çarpıyoruz: Maksimizasyon -> Min( - margin )
    c = -df_var["margin"].values

    A_ub = []
    b_ub = []

    # KISIT 1: Kapasite Kısıtı
    # Bir fabrikanın ürettiği tüm ürünlerin harcadığı toplam gün sayısı, `work_days` değerini aşamaz.
    # sum_{p, c} (X_pfc / capacity_pf) <= work_days
    unique_f = df_var["factory_id"].unique()
    for f in unique_f:
        f_indices = df_var[df_var["factory_id"] == f].index.tolist()
        
        if len(f_indices) > 0:
            a_row = np.zeros(num_vars)
            for idx in f_indices:
                cap = df_var.loc[idx, "capacity"]
                if cap > 0:
                    a_row[idx] = 1.0 / cap
                    
            A_ub.append(a_row)
            b_ub.append(work_days)
            
    # KISIT 2: Talep Kısıtı
    # Her p ürünü için c müşterisine gönderilen miktar -> min_demand <= sum(X_pfc) over f <= max_demand
    unique_pc = demand_price.drop_duplicates(subset=["product_id", "customer_id"])
    for _, row in unique_pc.iterrows():
        p = row["product_id"]
        customer_id = row["customer_id"]
        min_d = row["min_demand"]
        max_d = row["max_demand"]
        
        # Bu müşteri-ürün çiftine ait tüm (p, *, c) indeksleri
        indices = df_var[(df_var["product_id"] == p) & (df_var["customer_id"] == customer_id)].index.tolist()
        
        if len(indices) > 0:
            # -sum <= -min_demand  (Büyük eşit (>=) kısıtını küçük eşit (<=) kısıtına çeviriyoruz)
            a_row_min = np.zeros(num_vars)
            a_row_min[indices] = -1
            A_ub.append(a_row_min)
            b_ub.append(-min_d)
            
            # sum <= max_demand
            a_row_max = np.zeros(num_vars)
            a_row_max[indices] = 1
            A_ub.append(a_row_max)
            b_ub.append(max_d)
            
    # Eğer hiç kısıt oluşturulmadıysa boş dizi çevir (Böyle bir senaryoda genelde unbounded olur)
    A_ub = np.array(A_ub) if len(A_ub) > 0 else None
    b_ub = np.array(b_ub) if len(b_ub) > 0 else None
    
    # X_pfc >= 0 kısıtı (bounds). Kapasitesi 0 veya negatif olanların üretimini engelle:
    bounds = []
    for idx in range(num_vars):
        if df_var.loc[idx, "capacity"] <= 0:
            bounds.append((0, 0))
        else:
            bounds.append((0, None))

    try:
        # Çözücü parametreleri
        res = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
    except Exception as e:
        return {"status": "error", "message": f"Optimizasyon paketinde (ScyPy) hata oluştu: {str(e)}"}

    if not res.success:
        status_msg = res.message
        if res.status == 2:
            status_msg = "Model Infeasible (Çözümsüz). Talep ve Kapasite kısıtları birbiriyle çelişiyor. Lütfen müşterilerin minimum talep toplamlarının, fabrikaların üretim kapasitelerini aşıp aşmadığını kontrol edin."
        elif res.status == 3:
            status_msg = "Model Unbounded (Sınırsız). Maliyet - Fiyat ilişkisinde sınırsız şekilde kar edilebiliyor; kapasite ve talebi düzgün sınırlandırdığınızdan emin olun."
        return {"status": "error", "message": status_msg}

    # Başarılı Çözüm İşlemleri
    df_var["solution_qty"] = res.x
    
    # Optimize sonucu 0 atananlar hariç tut, (Hassasiyet için küçük hata payını temizleyelim)
    optimal_plan = df_var[df_var["solution_qty"] > 1e-5].copy()
    
    # Kazanç & Maliyet Hesaplamaları
    optimal_plan["total_profit"] = optimal_plan["solution_qty"] * optimal_plan["margin"]
    optimal_plan["total_cost"] = optimal_plan["solution_qty"] * optimal_plan["cost"]
    optimal_plan["total_revenue"] = optimal_plan["solution_qty"] * optimal_plan["price"]
    
    # Rapor KPI değerleri
    kpis = {
        "Total Profit": optimal_plan["total_profit"].sum(),
        "Total Production": optimal_plan["solution_qty"].sum(),
        "Total Cost": optimal_plan["total_cost"].sum(),
        "Total Revenue": optimal_plan["total_revenue"].sum()
    }
    
    # Gerekli Gün Sayısı hesaplama (Sıfıra bölme hatasını engellemek için kontrol eklenir)
    optimal_plan["required_days"] = np.where(optimal_plan["capacity"] > 0, 
                                             optimal_plan["solution_qty"] / optimal_plan["capacity"], 
                                             0)
    
    # Raporlanacak kolonları filtrele ve isimlendirmeleri güncelleştirmeye hazır hâle getir
    # Ürün isimlerini ve fabrika isimlerini okunaklılık için dahil etmek faydalı olabilir
    optimal_plan = optimal_plan.merge(products, on="product_id", how="left")
    optimal_plan = optimal_plan.merge(factories, on="factory_id", how="left")
    optimal_plan = optimal_plan.merge(customers, on="customer_id", how="left")
    
    # Sıralamayı kârlılığa göre (Büyükten küçüğe) olarak belirleme
    optimal_plan.sort_values(by="total_profit", ascending=False, inplace=True)
    
    # Sunum şablonu (Kullanıcıya gösterilecek sade tablo)
    cols = ["product_name", "factory_name", "customer_name", "solution_qty", "capacity", "required_days", "price", "cost", "margin", "total_profit"]
    # Bütün eşleşmeler sağlandıysa (name'ler boş gelmediyse) göster, yoksa ID'leri göster
    if all(c in optimal_plan.columns for c in cols):
        presentation_plan = optimal_plan[cols].copy()
        presentation_plan.rename(columns={
            "product_name": "Ürün",
            "factory_name": "Fabrika",
            "customer_name": "Müşteri",
            "solution_qty": "Gönderim Miktarı",
            "capacity": "Günlük Kapasite",
            "required_days": "Gerekli Gün Sayısı",
            "price": "Birim Fiyat",
            "cost": "Birim Maliyet",
            "margin": "Birim Kar Marjı",
            "total_profit": "Toplam Kar"
        }, inplace=True)
    else:
        # Fallback tablosu
        presentation_plan = optimal_plan[["product_id", "factory_id", "customer_id", "solution_qty", "capacity", "required_days", "total_profit"]]
        
    return {
        "status": "success",
        "plan": presentation_plan,
        "kpis": kpis
    }
