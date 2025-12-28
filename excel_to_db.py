import pandas as pd
import sqlite3
import os

# Excel dosyasının adı
excel_file = 'db.xlsx'

print(f"🔄 '{excel_file}' dosyası okunuyor, işlem başladı...")

# ---------------------------------------------------------
# ADIM 1: PERSONEL SAYFASINI OKU VE DÜZENLE
# ---------------------------------------------------------
try:
    # Personel sayfasını oku
    df_personel = pd.read_excel(excel_file, sheet_name='Personel')
    
    # Rolleri birleştirme fonksiyonu (Excel'deki 1'leri yazıya çevirir)
    def rol_birlestir(row):
        roller = []
        # Sütun isimleri Excel'de büyük harf olabilir, kontrol et
        if row.get('GARSON', 0) == 1: roller.append('Garson')
        if row.get('BARISTA', 0) == 1: roller.append('Barista')
        if row.get('MUTFAK', 0) == 1: roller.append('Mutfak')
        
        # Eğer hiçbiri seçili değilse 'Garson' varsayalım
        return ",".join(roller) if roller else "Garson"

    # Yeni tablo yapısını kur
    users_df = pd.DataFrame()
    users_df['username'] = df_personel['AD'].astype(str) # İsimler
    users_df['password'] = '123' # Herkese geçici şifre
    users_df['role'] = 'personel'
    users_df['skill'] = df_personel.apply(rol_birlestir, axis=1)
    
    # ID eşleştirmesi için lazım olacak
    users_df['original_id'] = df_personel['ID']

    print(f"✅ Personel listesi alındı: {len(users_df)} kişi.")

except Exception as e:
    print(f"❌ Personel sayfası okunurken hata: {e}")
    # Hata varsa devam etme, dur.
    exit()

# ---------------------------------------------------------
# ADIM 2: GÜNLERİ OKU VE DÖNÜŞTÜR
# ---------------------------------------------------------
gunler = ['Pazartesi', 'Sali', 'Carsamba', 'Persembe', 'Cuma', 'Cumartesi', 'Pazar']
availability_list = []

# Excel'deki tüm sayfa isimlerini alalım (Hata yapmamak için)
xl = pd.ExcelFile(excel_file)
mevcut_sayfalar = xl.sheet_names

for gun in gunler:
    # Excel'de "Sali" mi yazıyor "Salı" mı? Kontrol edelim.
    # Bu döngü, listedeki 'Sali' ismine en benzeyen sayfayı bulmaya çalışır.
    sayfa_adi = next((s for s in mevcut_sayfalar if gun.lower() in s.lower().replace('ı', 'i')), None)
    
    if not sayfa_adi:
        print(f"⚠️ '{gun}' için Excel sayfası bulunamadı, geçiliyor.")
        continue

    try:
        df = pd.read_excel(excel_file, sheet_name=sayfa_adi)
        
        # MELT İŞLEMİ: Sütunları satıra çevir
        # ID sabit kalır, diğer kolonlar (Saatler) satır olur
        melted = df.melt(id_vars=['ID'], var_name='Vardiya', value_name='Durum')
        
        # Sadece durumu 1 olanları (Müsaitleri) al
        melted = melted[melted['Durum'] == 1].copy()
        
        # Gün ismini ekle (Türkçe karakterleri düzeltmek istersen burada yapabilirsin)
        melted['Gun'] = gun.replace('Sali', 'Salı').replace('Carsamba', 'Çarşamba').replace('Persembe', 'Perşembe')
        
        # ID'ye göre Personel İsmine ulaş (Exceldeki ID ile Personel sayfasındaki ID eşleşir)
        merged = melted.merge(users_df[['original_id', 'username']], left_on='ID', right_on='original_id')
        
        # Temiz veriyi listeye at
        availability_list.append(merged[['username', 'Gun', 'Vardiya']])
        
        print(f"✅ {sayfa_adi} verileri işlendi.")

    except Exception as e:
        print(f"❌ {sayfa_adi} işlenirken hata: {e}")

# Hepsini birleştir
if availability_list:
    final_availability_df = pd.concat(availability_list, ignore_index=True)
else:
    final_availability_df = pd.DataFrame()

# ---------------------------------------------------------
# ADIM 3: VERİTABANINA (SQLITE) KAYDET
# ---------------------------------------------------------
db_name = 'database.db'

# Dosya varsa silelim, sıfırdan temiz kurulum olsun
if os.path.exists(db_name):
    os.remove(db_name)

conn = sqlite3.connect(db_name)
cursor = conn.cursor()

# 1. Users Tablosunu Kaydet
# Önce Admin'i ekleyelim (Excel'de yoktur muhtemelen)
admin_user = pd.DataFrame([{
    'username': 'admin', 
    'password': '1234', 
    'role': 'admin', 
    'skill': 'manager'
}])

# Admin ile personelleri birleştir
users_final = pd.concat([admin_user, users_df[['username', 'password', 'role', 'skill']]], ignore_index=True)

users_final.to_sql('users', conn, index=False, if_exists='replace')

# 2. Availability Tablosunu Kaydet
# Kolon isimlerini veritabanı formatına (küçük harf) çevir
final_availability_df.columns = ['username', 'gun', 'vardiya']
final_availability_df.to_sql('availability', conn, index=False, if_exists='replace')

conn.close()

print(f"\n🎉 HARİKA! '{db_name}' başarıyla oluşturuldu.")
print(f"📊 Toplam {len(users_final)} kullanıcı ve {len(final_availability_df)} müsaitlik kaydı yüklendi.")
print("👉 Şimdi 'python app.py' komutunu çalıştırabilirsin.")