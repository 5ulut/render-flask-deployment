import sqlite3
from datetime import datetime, timedelta
from collections import defaultdict
import random
import pandas as pd
import os
from openpyxl import load_workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

# Veritabanı bağlantısı
DB_NAME = 'database.db'

# Günlük vardiya ihtiyaçları
GUNLUK_VARDIYALAR = [
    {'rol': 'Barista', 'baslangic': '13:00', 'bitis': '23:00', 'sayi': 1},
    {'rol': 'Garson', 'baslangic': '8:30', 'bitis': '17:30', 'sayi': 1},
    {'rol': 'Garson', 'baslangic': '12:00', 'bitis': '23:00', 'sayi': 1},
    {'rol': 'Garson', 'baslangic': '14:00', 'bitis': '23:00', 'sayi': 1},
    {'rol': 'Garson', 'baslangic': '16:00', 'bitis': '23:00', 'sayi': 1},
    {'rol': 'Mutfak', 'baslangic': '8:30', 'bitis': '17:30', 'sayi': 1},
    {'rol': 'Mutfak', 'baslangic': '13:00', 'bitis': '23:00', 'sayi': 1},
    {'rol': 'Mutfak', 'baslangic': '15:00', 'bitis': '23:00', 'sayi': 1},
]

# Haftanın günleri
GUNLER = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar']

def vardiya_anahtari_olustur(baslangic, bitis):
    """Vardiya saatlerini anahtar olarak kullanmak için"""
    return f"{baslangic}-{bitis}"

def personel_rollerini_al(skill_str):
    """Personelin skill alanından rollerini çıkarır (virgülle ayrılmış olabilir)"""
    if not skill_str:
        return []
    roller = [r.strip() for r in skill_str.split(',')]
    return roller

def veritabanindan_personelleri_al():
    """Veritabanından tüm personelleri ve rollerini alır"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("SELECT username, skill FROM users WHERE role = 'personel'")
    personeller = {}
    
    for row in cursor.fetchall():
        username, skill = row
        roller = personel_rollerini_al(skill)
        personeller[username] = roller
    
    conn.close()
    return personeller

def veritabanindan_musaitlikleri_al():
    """Veritabanından tüm müsaitlik bilgilerini alır"""
    import os
    db_path = os.path.abspath(DB_NAME)
    print(f"📂 Veritabanı yolu: {db_path}")
    print(f"📂 Veritabanı dosyası var mı: {os.path.exists(db_path)}")
    
    conn = sqlite3.connect(DB_NAME, timeout=10.0)
    # WAL mode kullanarak eşzamanlı okuma/yazma desteği
    conn.execute("PRAGMA journal_mode=WAL")
    # Okuma sırasında güncel verileri görmek için
    conn.execute("PRAGMA read_uncommitted=0")
    cursor = conn.cursor()
    
    # Tablo var mı kontrol et
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='availability'")
    if not cursor.fetchone():
        print("⚠️ availability tablosu bulunamadı!")
        conn.close()
        return defaultdict(lambda: defaultdict(set))
    
    cursor.execute("SELECT username, gun, vardiya FROM availability ORDER BY username, gun, vardiya")
    musaitlikler = defaultdict(lambda: defaultdict(set))
    
    kayit_sayisi = 0
    for row in cursor.fetchall():
        username, gun, vardiya = row
        musaitlikler[username][gun].add(vardiya)
        kayit_sayisi += 1
    
    conn.close()
    print(f"📊 Veritabanından {kayit_sayisi} müsaitlik kaydı yüklendi")
    return musaitlikler

def vardiya_eslesiyor_mu(istek_baslangic, istek_bitis, musait_vardiya_str):
    """İstenen vardiya saatleri ile müsait vardiya string'inin eşleşip eşleşmediğini kontrol eder"""
    # Tam eşleşme kontrolü
    vardiya_anahtari = f"{istek_baslangic}-{istek_bitis}"
    if vardiya_anahtari == musait_vardiya_str:
        return True
    
    # Müsait vardiya string'inden başlangıç ve bitiş saatlerini çıkar
    # Formatlar: "13:00-23:00", "8:30-17:30" gibi olabilir
    if '-' in musait_vardiya_str:
        try:
            musait_baslangic, musait_bitis = musait_vardiya_str.split('-', 1)
            musait_baslangic = musait_baslangic.strip()
            musait_bitis = musait_bitis.strip()
            
            # Eğer istenen vardiya, müsait vardiyanın içindeyse (başlangıç ve bitiş müsait aralıkta)
            if musait_baslangic <= istek_baslangic <= musait_bitis and musait_baslangic <= istek_bitis <= musait_bitis:
                return True
        except:
            pass
    
    # Kısmi eşleşme kontrolü (string içinde geçiyor mu?)
    if istek_baslangic in musait_vardiya_str or istek_bitis in musait_vardiya_str:
        return True
    
    return False

def personel_rol_yapabilir_mi(personel, rol, personel_rolleri):
    """Personelin belirli bir rolü yapıp yapamayacağını kontrol eder"""
    if personel not in personel_rolleri:
        return False
    return rol in personel_rolleri[personel]

def vardiya_olustur():
    """Haftalık vardiya programını oluşturur (adil dağılım ile)"""
    print("🔄 Vardiya programı oluşturuluyor...")
    personeller = veritabanindan_personelleri_al()
    print(f"👥 {len(personeller)} personel bulundu")
    
    musaitlikler = veritabanindan_musaitlikleri_al()
    # Debug: Müsaitlikleri göster
    for username, gunler in musaitlikler.items():
        for gun, vardiyalar in gunler.items():
            print(f"  {username} - {gun}: {', '.join(vardiyalar)}")
    
    # Haftalık vardiya programı: {gun: [vardiya_dict, ...]}
    haftalik_program = {gun: [] for gun in GUNLER}
    
    # Her personel için o ana kadar kaç gün çalıştığını takip et (adil dağılım için)
    personel_calisma_gunleri = {personel: 0 for personel in personeller.keys()}
    
    # Her gün için vardiya ataması yap
    for gun in GUNLER:
        # Bu gün için atanan personelleri takip et (bir personel sadece bir vardiyada olabilir)
        gun_atanan_personeller = set()
        
        # Her vardiya ihtiyacı için personel ataması yap
        for vardiya in GUNLUK_VARDIYALAR:
            rol = vardiya['rol']
            baslangic = vardiya['baslangic']
            bitis = vardiya['bitis']
            sayi = vardiya['sayi']
            
            vardiya_anahtari = vardiya_anahtari_olustur(baslangic, bitis)
            
            # Bu rol ve vardiya için uygun personelleri bul
            uygun_personeller = []
            
            for personel, roller in personeller.items():
                # Personel daha önce bu gün atanmış mı?
                if personel in gun_atanan_personeller:
                    continue
                
                # Personel bu rolü yapabilir mi?
                if not personel_rol_yapabilir_mi(personel, rol, personeller):
                    continue
                
                # Personel bu vardiyada müsait mi?
                musait = False
                if personel in musaitlikler and gun in musaitlikler[personel]:
                    for musait_vardiya in musaitlikler[personel][gun]:
                        if vardiya_eslesiyor_mu(baslangic, bitis, musait_vardiya):
                            musait = True
                            print(f"  ✅ {personel} {gun} günü {baslangic}-{bitis} vardiyasında müsait (DB: {musait_vardiya})")
                            break
                    if not musait:
                        musaitlik_listesi = list(musaitlikler[personel][gun]) if gun in musaitlikler[personel] else []
                        print(f"  ❌ {personel} {gun} günü {baslangic}-{bitis} vardiyasında müsait değil (Müsaitlikler: {musaitlik_listesi})")
                
                if musait:
                    # Personel ve o ana kadar çalıştığı gün sayısını ekle
                    uygun_personeller.append({
                        'personel': personel,
                        'calisma_gunleri': personel_calisma_gunleri[personel]
                    })
            
            # Uygun personelleri çalışma günü sayısına göre sırala (az çalışan önce)
            # Eşit sayıda çalışanlar varsa rastgele sırala
            uygun_personeller.sort(key=lambda x: (x['calisma_gunleri'], random.random()))
            
            # İhtiyaç duyulan sayı kadar personel ataması yap
            atanan_sayisi = 0
            for personel_info in uygun_personeller:
                if atanan_sayisi >= sayi:
                    break
                
                personel = personel_info['personel']
                if personel not in gun_atanan_personeller:
                    vardiya_kaydi = {
                        'personel': personel,
                        'rol': rol,
                        'baslangic': baslangic,
                        'bitis': bitis
                    }
                    haftalik_program[gun].append(vardiya_kaydi)
                    gun_atanan_personeller.add(personel)
                    # Bu personelin çalışma günü sayısını artır
                    personel_calisma_gunleri[personel] += 1
                    atanan_sayisi += 1
                    print(f"  📌 {personel} atandı ({personel_calisma_gunleri[personel]}. gün)")
            
            # Eğer yeterli personel bulunamadıysa eksik vardiyaları ekle
            eksik_sayisi = sayi - atanan_sayisi
            for _ in range(eksik_sayisi):
                vardiya_kaydi = {
                    'personel': 'Eksik',
                    'rol': rol,
                    'baslangic': baslangic,
                    'bitis': bitis
                }
                haftalik_program[gun].append(vardiya_kaydi)
    
    # Son durumu göster (adil dağılım kontrolü)
    print("\n📊 Personel çalışma günleri özeti:")
    for personel, gun_sayisi in sorted(personel_calisma_gunleri.items(), key=lambda x: x[1]):
        print(f"  {personel}: {gun_sayisi} gün")
    
    return haftalik_program

def programi_goster(haftalik_program):
    """Haftalık vardiya programını konsola yazdırır (opsiyonel, CLI için)"""
    print("\n" + "="*80)
    print("HAFTALIK VARDIYA PROGRAMI")
    print("="*80)
    
    for gun in GUNLER:
        print(f"\n{gun.upper()}")
        print("-" * 80)
        
        if not haftalik_program[gun]:
            print("  (Bu gün için vardiya ataması yapılamadı)")
            continue
        
        # Role göre grupla
        role_gore = defaultdict(list)
        for vardiya in haftalik_program[gun]:
            role_gore[vardiya['rol']].append(vardiya)
        
        # Tüm vardiyaları göster (eksik olanlar dahil)
        # Önce her rol için beklenen vardiyaları kontrol et
        beklenen_vardiyalar = {}
        for vardiya in GUNLUK_VARDIYALAR:
            rol = vardiya['rol']
            vardiya_anahtari = f"{vardiya['baslangic']}-{vardiya['bitis']}"
            if rol not in beklenen_vardiyalar:
                beklenen_vardiyalar[rol] = []
            beklenen_vardiyalar[rol].append(vardiya_anahtari)
        
        for rol in ['Barista', 'Garson', 'Mutfak']:
            # Bu rol için atanan vardiyaları al
            atanan_vardiyalar = role_gore.get(rol, [])
            
            # Bu rol için beklenen tüm vardiyaları kontrol et
            if rol in beklenen_vardiyalar:
                print(f"\n  {rol}:")
                # Beklenen her vardiya için kontrol et
                for beklenen_vardiya_anahtari in beklenen_vardiyalar[rol]:
                    baslangic, bitis = beklenen_vardiya_anahtari.split('-')
                    # Bu vardiya atanmış mı?
                    atandi = False
                    for vardiya in atanan_vardiyalar:
                        if vardiya['baslangic'] == baslangic and vardiya['bitis'] == bitis:
                            print(f"    • {vardiya['personel']:20s} | {vardiya['baslangic']:5s} - {vardiya['bitis']:5s}")
                            atandi = True
                            break
                    # Eğer atanmadıysa eksik olarak göster
                    if not atandi:
                        print(f"    • {'Eksik':20s} | {baslangic:5s} - {bitis:5s}")

def veritabani_sifirla():
    """
    Vardiyalar ve availability tablolarını sıfırlar (yeni hafta için)
    Users tablosu korunur
    """
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    try:
        # Vardiyalar tablosunu temizle
        cursor.execute("DELETE FROM vardiyalar")
        print("🗑️ Vardiyalar tablosu temizlendi")
        
        # Availability tablosunu temizle (personel müsaitlikleri)
        cursor.execute("DELETE FROM availability")
        print("🗑️ Availability tablosu temizlendi (personel müsaitlikleri silindi)")
        
        # Users tablosu korunuyor (silinmiyor)
        print("✅ Users tablosu korundu")
        
        # Excel dosyasını da sil (varsa)
        import os
        excel_dosyasi = 'vardiya_programi.xlsx'
        if os.path.exists(excel_dosyasi):
            try:
                os.remove(excel_dosyasi)
                print("🗑️ Excel dosyası silindi")
            except:
                pass  # Dosya silinemezse devam et
        
        conn.commit()
        print("✅ Veritabanı sıfırlama tamamlandı")
        return True
    except Exception as e:
        conn.rollback()
        print(f"❌ Veritabanı sıfırlama hatası: {str(e)}")
        raise Exception(f"Veritabanı sıfırlama hatası: {str(e)}")
    finally:
        conn.close()

def programi_veritabanina_kaydet(haftalik_program):
    """Haftalık vardiya programını veritabanına kaydeder"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Vardiya tablosunu oluştur (varsa sil ve yeniden oluştur)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vardiyalar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            gun TEXT NOT NULL,
            personel TEXT NOT NULL,
            rol TEXT NOT NULL,
            baslangic TEXT NOT NULL,
            bitis TEXT NOT NULL,
            olusturma_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Eski kayıtları temizle (isteğe bağlı - yorum satırı yapılabilir)
    cursor.execute("DELETE FROM vardiyalar")
    
    # Yeni vardiyaları ekle (eksik olanlar dahil)
    for gun in GUNLER:
        for vardiya in haftalik_program[gun]:
            cursor.execute("""
                INSERT INTO vardiyalar (gun, personel, rol, baslangic, bitis)
                VALUES (?, ?, ?, ?, ?)
            """, (gun, vardiya['personel'], vardiya['rol'], 
                  vardiya['baslangic'], vardiya['bitis']))
    
    conn.commit()
    conn.close()

def veritabanindan_programi_al():
    """Veritabanından kaydedilmiş vardiya programını alır"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT gun, personel, rol, baslangic, bitis 
        FROM vardiyalar 
        ORDER BY gun, rol, baslangic
    """)
    
    haftalik_program = {gun: [] for gun in GUNLER}
    
    for row in cursor.fetchall():
        gun, personel, rol, baslangic, bitis = row
        vardiya_kaydi = {
            'personel': personel,
            'rol': rol,
            'baslangic': baslangic,
            'bitis': bitis
        }
        haftalik_program[gun].append(vardiya_kaydi)
    
    conn.close()
    return haftalik_program

def programi_excel_olarak_kaydet(haftalik_program, dosya_adi='vardiya_programi.xlsx'):
    """Vardiya programını template formatında Excel dosyası olarak kaydeder"""
    try:
        from openpyxl import Workbook, load_workbook
        from datetime import datetime
        
        # Template dosyasını yükle (varsa)
        template_yolu = 'template.xlsx'
        if os.path.exists(template_yolu):
            try:
                wb = load_workbook(template_yolu)
                ws = wb.active
                # Template'deki stilleri koru
                template_stiller = True
            except:
                wb = Workbook()
                ws = wb.active
                template_stiller = False
        else:
            wb = Workbook()
            ws = wb.active
            template_stiller = False
        
        ws.title = "Vardiya Programı"
        
        # Tarih aralığını hesapla (bu hafta)
        bugun = datetime.now()
        hafta_basi = bugun - timedelta(days=bugun.weekday())
        hafta_sonu = hafta_basi + timedelta(days=6)
        
        # Türkçe ay isimleri
        ay_isimleri = {
            1: 'OCAK', 2: 'ŞUBAT', 3: 'MART', 4: 'NİSAN', 5: 'MAYIS', 6: 'HAZİRAN',
            7: 'TEMMUZ', 8: 'AĞUSTOS', 9: 'EYLÜL', 10: 'EKİM', 11: 'KASIM', 12: 'ARALIK'
        }
        
        tarih_araligi = f"{hafta_basi.day}{ay_isimleri[hafta_basi.month]}-{hafta_sonu.day}{ay_isimleri[hafta_sonu.month]}"
        
        # Gün isimlerini template formatına çevir
        gun_isimleri = {
            'Pazartesi': 'PAZARTESİ',
            'Salı': 'SALI',
            'Çarşamba': 'ÇARŞAMBA',
            'Perşembe': 'PERŞEMBE',
            'Cuma': 'CUMA',
            'Cumartesi': 'CUMARTESİ',
            'Pazar': 'PAZAR'
        }
        
        # İlk satır: Tarih aralığı ve günler
        ws['A1'] = tarih_araligi
        for idx, gun in enumerate(GUNLER, start=2):
            ws.cell(row=1, column=idx, value=gun_isimleri.get(gun, gun.upper()))
        
        # Vardiya satırlarını oluştur
        satir_no = 2
        
        # Günlük vardiya ihtiyaçlarını sırala (rol ve saat sırasına göre)
        vardiya_satirlari = []
        for vardiya in GUNLUK_VARDIYALAR:
            rol = vardiya['rol'].upper()
            baslangic = vardiya['baslangic'].replace(':', '.')
            bitis = vardiya['bitis'].replace(':', '.')
            vardiya_etiketi = f"{rol}({baslangic}-{bitis})"
            vardiya_satirlari.append({
                'etiketi': vardiya_etiketi,
                'rol': vardiya['rol'],
                'baslangic': vardiya['baslangic'],
                'bitis': vardiya['bitis']
            })
        
        # Her vardiya için satır oluştur
        for vardiya_info in vardiya_satirlari:
            ws.cell(row=satir_no, column=1, value=vardiya_info['etiketi'])
            
            # Her gün için personel ismini yaz
            for col_idx, gun in enumerate(GUNLER, start=2):
                # Bu gün ve vardiya için personel bul
                personel_ismi = None
                gun_vardiyalari = haftalik_program.get(gun, [])
                for v in gun_vardiyalari:
                    if (v['rol'] == vardiya_info['rol'] and 
                        v['baslangic'] == vardiya_info['baslangic'] and 
                        v['bitis'] == vardiya_info['bitis']):
                        personel_ismi = v['personel']
                        break
                
                if personel_ismi and personel_ismi != 'Eksik':
                    ws.cell(row=satir_no, column=col_idx, value=personel_ismi)
            
            satir_no += 1
        
        # Stil ayarları (template yoksa)
        if not template_stiller:
            # Başlık satırı
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF", size=11)
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            
            # Sütun genişlikleri
            ws.column_dimensions['A'].width = 25
            for col in range(2, 9):
                ws.column_dimensions[get_column_letter(col)].width = 15
            
            # Satır yükseklikleri
            ws.row_dimensions[1].height = 25
        
        wb.save(dosya_adi)
        return dosya_adi
    except Exception as e:
        raise Exception(f"Excel kaydetme hatası: {str(e)}")

def musaitlikleri_excel_olarak_kaydet(dosya_adi='personel_musaitlikleri.xlsx'):
    """Personel müsaitliklerini template formatında Excel dosyası olarak kaydeder"""
    try:
        from openpyxl import Workbook, load_workbook
        import shutil
        
        # Tüm müsaitlikleri al
        musaitlikler = tum_musaitlikleri_al()
        personeller = veritabanindan_personelleri_al()
        
        # Template dosyasını yükle (varsa)
        template_yolu = 'template.xlsx'
        template_vardiya_sirasi = []  # Template'deki vardiya etiketleri (sadece saat aralıkları)
        template_vardiya_formatlari = {}  # Template formatı -> (rol, baslangic, bitis) eşleşmesi
        if os.path.exists(template_yolu):
            try:
                wb = load_workbook(template_yolu)
                ws = wb.active
                # Template'deki stilleri koru
                template_stiller = True
                # Template'den vardiya sırasını ve formatlarını oku (temizlemeden önce)
                for row in range(2, ws.max_row + 1):
                    vardiya_etiketi = ws.cell(row=row, column=1).value
                    if vardiya_etiketi:
                        template_vardiya_sirasi.append(vardiya_etiketi)
                        # Template formatını parse et ve hangi vardiyaya karşılık geldiğini bul
                        # Format: '(8.30-17.30)' veya '12.00-23.00)' veya '13:00-23:00)'
                        # Parantezleri ve noktaları temizle
                        saat_araligi = str(vardiya_etiketi).strip('()')
                        # Saat aralığını parse et
                        if '-' in saat_araligi:
                            baslangic_str, bitis_str = saat_araligi.split('-', 1)
                            # Noktayı iki nokta üst üste ile değiştir (eğer varsa)
                            baslangic_normalized = baslangic_str.replace('.', ':')
                            bitis_normalized = bitis_str.replace('.', ':')
                            # GUNLUK_VARDIYALAR'dan eşleşeni bul
                            for vardiya in GUNLUK_VARDIYALAR:
                                if vardiya['baslangic'] == baslangic_normalized and vardiya['bitis'] == bitis_normalized:
                                    template_vardiya_formatlari[vardiya_etiketi] = vardiya
                                    break
                # Mevcut verileri temizle (2. satırdan itibaren, 2. sütundan itibaren)
                for row in range(2, ws.max_row + 1):
                    for col in range(2, ws.max_column + 1):
                        ws.cell(row=row, column=col).value = None
            except Exception as e:
                print(f"Template yükleme hatası: {e}")
                wb = Workbook()
                ws = wb.active
                template_stiller = False
        else:
            wb = Workbook()
            ws = wb.active
            template_stiller = False
        
        ws.title = "Müsaitlikler"
        
        # Tarih aralığını hesapla (bu hafta)
        bugun = datetime.now()
        hafta_basi = bugun - timedelta(days=bugun.weekday())
        hafta_sonu = hafta_basi + timedelta(days=6)
        
        # Türkçe ay isimleri
        ay_isimleri = {
            1: 'OCAK', 2: 'ŞUBAT', 3: 'MART', 4: 'NİSAN', 5: 'MAYIS', 6: 'HAZİRAN',
            7: 'TEMMUZ', 8: 'AĞUSTOS', 9: 'EYLÜL', 10: 'EKİM', 11: 'KASIM', 12: 'ARALIK'
        }
        
        tarih_araligi = f"{hafta_basi.day}{ay_isimleri[hafta_basi.month]}-{hafta_sonu.day}{ay_isimleri[hafta_sonu.month]}"
        
        # Gün isimlerini template formatına çevir
        gun_isimleri = {
            'Pazartesi': 'PAZARTESİ',
            'Salı': 'SALI',
            'Çarşamba': 'ÇARŞAMBA',
            'Perşembe': 'PERŞEMBE',
            'Cuma': 'CUMA',
            'Cumartesi': 'CUMARTESİ',
            'Pazar': 'PAZAR'
        }
        
        # İlk satır: Tarih aralığı ve günler
        ws['A1'] = tarih_araligi
        for idx, gun in enumerate(GUNLER, start=2):
            ws.cell(row=1, column=idx, value=gun_isimleri.get(gun, gun.upper()))
        
        # Template'den vardiya sırasını kullan (yukarıda okundu)
        
        # Vardiyaları template sırasına göre sırala
        vardiyalar_sirali = []
        if template_vardiya_sirasi:
            # Template'deki her vardiya etiketi için eşleşen vardiyayı bul
            for template_etiketi in template_vardiya_sirasi:
                if template_etiketi in template_vardiya_formatlari:
                    vardiyalar_sirali.append((template_etiketi, template_vardiya_formatlari[template_etiketi]))
                else:
                    # Template'de eşleşme bulunamadı, saat aralığını parse et
                    saat_araligi = str(template_etiketi).strip('()')
                    if '-' in saat_araligi:
                        baslangic_str, bitis_str = saat_araligi.split('-', 1)
                        baslangic_normalized = baslangic_str.replace('.', ':')
                        bitis_normalized = bitis_str.replace('.', ':')
                        for vardiya in GUNLUK_VARDIYALAR:
                            if vardiya['baslangic'] == baslangic_normalized and vardiya['bitis'] == bitis_normalized:
                                vardiyalar_sirali.append((template_etiketi, vardiya))
                                break
            # Template'de olmayan vardiyaları ekle
            for vardiya in GUNLUK_VARDIYALAR:
                vardiya_anahtari = vardiya_anahtari_olustur(vardiya['baslangic'], vardiya['bitis'])
                bulundu = False
                for template_etiketi, v in vardiyalar_sirali:
                    if v['baslangic'] == vardiya['baslangic'] and v['bitis'] == vardiya['bitis']:
                        bulundu = True
                        break
                if not bulundu:
                    # Varsayılan format oluştur
                    baslangic_format = vardiya['baslangic'].replace(':', '.')
                    bitis_format = vardiya['bitis'].replace(':', '.')
                    default_etiketi = f"({baslangic_format}-{bitis_format})"
                    vardiyalar_sirali.append((default_etiketi, vardiya))
        else:
            # Template yoksa GUNLUK_VARDIYALAR sırasını kullan
            for vardiya in GUNLUK_VARDIYALAR:
                baslangic_format = vardiya['baslangic'].replace(':', '.')
                bitis_format = vardiya['bitis'].replace(':', '.')
                default_etiketi = f"({baslangic_format}-{bitis_format})"
                vardiyalar_sirali.append((default_etiketi, vardiya))
        
        # Her vardiya için satır oluştur
        satir_no = 2
        for template_etiketi, vardiya in vardiyalar_sirali:
            rol = vardiya['rol']
            baslangic = vardiya['baslangic']
            bitis = vardiya['bitis']
            
            vardiya_anahtari = vardiya_anahtari_olustur(baslangic, bitis)
            
            # İlk sütuna template formatındaki vardiya etiketini yaz (rol ismi olmadan)
            ws.cell(row=satir_no, column=1, value=template_etiketi)
            
            # Her gün için müsait olan personelleri bul
            for col_idx, gun in enumerate(GUNLER, start=2):
                müsait_personeller = []
                
                # Tüm personelleri kontrol et
                for username in musaitlikler.keys():
                    gun_musaitlikler = musaitlikler[username].get(gun, [])
                    # Bu gün bu vardiyada müsait mi?
                    if vardiya_anahtari in gun_musaitlikler:
                        # Personelin bu vardiyaya uygun rolü var mı kontrol et
                        personel_rolleri = personeller.get(username, [])
                        if rol in personel_rolleri:
                            müsait_personeller.append(username)
                
                # Müsait personelleri virgülle ayırarak yaz
                if müsait_personeller:
                    personel_str = ','.join(sorted(müsait_personeller))
                    ws.cell(row=satir_no, column=col_idx, value=personel_str)
            
            satir_no += 1
        
        # Stil ayarları (template yoksa)
        if not template_stiller:
            # Başlık satırı
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF", size=11)
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            
            # Sütun genişlikleri
            ws.column_dimensions['A'].width = 25
            for col in range(2, 9):
                ws.column_dimensions[get_column_letter(col)].width = 20
            
            # Satır yükseklikleri
            ws.row_dimensions[1].height = 25
        
        wb.save(dosya_adi)
        return dosya_adi
    except Exception as e:
        raise Exception(f"Excel kaydetme hatası: {str(e)}")

def personel_musaitligi_kaydet(username, musaitlikler):
    """
    Personelin müsaitliklerini veritabanına kaydeder
    musaitlikler: {gun: [vardiya_listesi]} formatında
    """
    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Availability tablosunun var olduğundan emin ol
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS availability (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                gun TEXT NOT NULL,
                vardiya TEXT NOT NULL,
                UNIQUE(username, gun, vardiya)
            )
        """)
        
        # Önce bu personelin eski müsaitliklerini sil
        cursor.execute("DELETE FROM availability WHERE username = ?", (username,))
        
        # Yeni müsaitlikleri ekle
        for gun, vardiya_listesi in musaitlikler.items():
            if vardiya_listesi:  # Boş liste kontrolü
                for vardiya in vardiya_listesi:
                    try:
                        cursor.execute("""
                            INSERT INTO availability (username, gun, vardiya)
                            VALUES (?, ?, ?)
                        """, (username, gun, vardiya))
                    except sqlite3.IntegrityError:
                        # Zaten varsa atla (UNIQUE constraint)
                        pass
        
        conn.commit()
        print(f"💾 {username} için {sum(len(v) for v in musaitlikler.values())} müsaitlik kaydı veritabanına kaydedildi")
    except Exception as e:
        if conn:
            conn.rollback()
        raise Exception(f"Veritabanı kayıt hatası: {str(e)}")
    finally:
        if conn:
            conn.close()

def personel_musaitligi_al(username):
    """Personelin müsaitliklerini veritabanından alır"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT gun, vardiya 
        FROM availability 
        WHERE username = ?
        ORDER BY gun, vardiya
    """, (username,))
    
    musaitlikler = defaultdict(list)
    for row in cursor.fetchall():
        gun, vardiya = row
        musaitlikler[gun].append(vardiya)
    
    conn.close()
    return dict(musaitlikler)

def tum_musaitlikleri_al():
    """Tüm personellerin müsaitliklerini getirir"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT username, gun, vardiya 
        FROM availability 
        ORDER BY username, gun, vardiya
    """)
    
    musaitlikler = defaultdict(lambda: defaultdict(list))
    for row in cursor.fetchall():
        username, gun, vardiya = row
        musaitlikler[username][gun].append(vardiya)
    
    conn.close()
    return dict(musaitlikler)

def kullanici_dogrula(username, password):
    """Kullanıcı adı ve şifre doğrulaması yapar"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT username, role, skill 
        FROM users 
        WHERE username = ? AND password = ?
    """, (username, password))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return {
            'username': result[0],
            'role': result[1],
            'skill': result[2]
        }
    return None

# CLI için main fonksiyonu (opsiyonel)
def main():
    """Ana fonksiyon (CLI için)"""
    print("="*80)
    print("HAFTALIK VARDIYA OTOMASYON PROGRAMI")
    print("="*80)
    
    try:
        # Vardiya programını oluştur
        haftalik_program = vardiya_olustur()
        
        # Programı göster
        programi_goster(haftalik_program)
        
        # Veritabanına kaydet
        programi_veritabanina_kaydet(haftalik_program)
        
        print("\n" + "="*80)
        print("İşlem tamamlandı!")
        print("="*80)
        
    except Exception as e:
        print(f"\n❌ Hata oluştu: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()

