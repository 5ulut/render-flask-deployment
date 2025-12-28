from flask import Flask, render_template, jsonify, request, session, redirect, url_for, send_file
import vardiya_otomasyon as vardiya
import os
from functools import wraps

app = Flask(__name__)
app.secret_key = 'vardiya_otomasyon_secret_key_2024'  # Production'da değiştirilmeli

# Login gerekli decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Admin gerekli decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            return jsonify({'success': False, 'message': 'Yetkiniz yok!'}), 403
        return f(*args, **kwargs)
    return decorated_function

# Ana sayfa - login kontrolü
@app.route('/')
def index():
    if 'username' in session:
        if session.get('role') == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('personel_dashboard'))
    return redirect(url_for('login'))

# Login sayfası
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        user = vardiya.kullanici_dogrula(username, password)
        if user:
            session['username'] = user['username']
            session['role'] = user['role']
            session['skill'] = user['skill']
            
            return jsonify({
                'success': True,
                'message': 'Giriş başarılı!',
                'role': user['role']
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Kullanıcı adı veya şifre hatalı!'
            }), 401
    
    return render_template('login.html')

# Logout
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# Personel Dashboard
@app.route('/personel')
@login_required
def personel_dashboard():
    if session.get('role') == 'admin':
        return redirect(url_for('admin_dashboard'))
    return render_template('personel_dashboard.html')

# Admin Dashboard
@app.route('/admin')
@login_required
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('personel_dashboard'))
    return render_template('admin_dashboard.html')

# API: Personel bilgilerini getir
@app.route('/api/personel/bilgi', methods=['GET'])
@login_required
def personel_bilgi():
    username = session['username']
    skill = session.get('skill', '')
    roller = vardiya.personel_rollerini_al(skill) if skill else []
    return jsonify({
        'success': True,
        'username': username,
        'roller': roller
    })

# API: Personel müsaitliğini getir
@app.route('/api/personel/musaitlik', methods=['GET'])
@login_required
def personel_musaitlik_get():
    username = session['username']
    musaitlikler = vardiya.personel_musaitligi_al(username)
    return jsonify({
        'success': True,
        'musaitlikler': musaitlikler
    })

# API: Personel müsaitliğini kaydet
@app.route('/api/personel/musaitlik', methods=['POST'])
@login_required
def personel_musaitlik_kaydet():
    username = session['username']
    skill = session.get('skill', '')
    kullanici_rolleri = vardiya.personel_rollerini_al(skill) if skill else []
    
    data = request.get_json()
    musaitlikler = data.get('musaitlikler', {})
    
    # Vardiya-rol eşleştirmesi
    VARDIYA_ROLLER = {
        '8:30-17:30': ['Garson', 'Mutfak'],
        '12:00-23:00': ['Garson'],
        '13:00-23:00': ['Barista', 'Mutfak'],
        '14:00-23:00': ['Garson'],
        '15:00-23:00': ['Mutfak'],
        '16:00-23:00': ['Garson']
    }
    
    # Kullanıcının seçtiği vardiyaları kontrol et
    for gun, vardiya_listesi in musaitlikler.items():
        for vardiya_saati in vardiya_listesi:
            vardiya_rolleri = VARDIYA_ROLLER.get(vardiya_saati, [])
            # Kullanıcının en az bir rolü bu vardiyaya uygun olmalı
            if not any(rol in vardiya_rolleri for rol in kullanici_rolleri):
                return jsonify({
                    'success': False,
                    'message': f'{vardiya_saati} vardiyası sizin rolünüze uygun değil!'
                }), 400
    
    try:
        vardiya.personel_musaitligi_kaydet(username, musaitlikler)
        # Kayıt başarılı - veritabanını kontrol et
        kayitli_musaitlikler = vardiya.personel_musaitligi_al(username)
        return jsonify({
            'success': True,
            'message': 'Müsaitlikler başarıyla kaydedildi!',
            'kayitli_musaitlikler': kayitli_musaitlikler  # Debug için
        })
    except Exception as e:
        import traceback
        print(f"Kayıt hatası: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        }), 500

# API: Tüm müsaitlikleri getir (Admin)
@app.route('/api/admin/musaitlikler', methods=['GET'])
@admin_required
def tum_musaitlikler():
    musaitlikler = vardiya.tum_musaitlikleri_al()
    return jsonify({
        'success': True,
        'musaitlikler': musaitlikler
    })

# API: Vardiya programı oluştur (Admin)
@app.route('/api/admin/vardiya-olustur', methods=['POST'])
@admin_required
def vardiya_olustur_api():
    try:
        # Vardiya programını oluştur
        haftalik_program = vardiya.vardiya_olustur()
        
        # Veritabanına kaydet
        vardiya.programi_veritabanina_kaydet(haftalik_program)
        
        # Excel olarak kaydet
        excel_dosyasi = vardiya.programi_excel_olarak_kaydet(haftalik_program)
        
        return jsonify({
            'success': True,
            'message': 'Vardiya programı başarıyla oluşturuldu!',
            'program': haftalik_program,
            'excel_dosyasi': excel_dosyasi
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        }), 500

# API: Vardiya programını getir
@app.route('/api/vardiya-programi', methods=['GET'])
@login_required
def vardiya_programi_api():
    try:
        haftalik_program = vardiya.veritabanindan_programi_al()
        return jsonify({
            'success': True,
            'program': haftalik_program
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        }), 500

# API: Vardiya programı Excel dosyasını indir
@app.route('/api/download-excel')
@admin_required
def download_excel():
    try:
        # Son oluşturulan Excel dosyasını bul
        excel_dosyasi = 'vardiya_programi.xlsx'
        if os.path.exists(excel_dosyasi):
            return send_file(excel_dosyasi, as_attachment=True, download_name='vardiya_programi.xlsx')
        else:
            return jsonify({
                'success': False,
                'message': 'Excel dosyası bulunamadı!'
            }), 404
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        }), 500

# API: Personel müsaitlikleri Excel dosyasını indir
@app.route('/api/download-musaitlik-excel')
@admin_required
def download_musaitlik_excel():
    try:
        # Müsaitlikleri Excel'e kaydet
        excel_dosyasi = vardiya.musaitlikleri_excel_olarak_kaydet()
        if os.path.exists(excel_dosyasi):
            return send_file(excel_dosyasi, as_attachment=True, download_name='personel_musaitlikleri.xlsx')
        else:
            return jsonify({
                'success': False,
                'message': 'Excel dosyası oluşturulamadı!'
            }), 500
    except Exception as e:
        import traceback
        print(f"Müsaitlik Excel hatası: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        }), 500

# API: Veritabanını sıfırla (Admin)
@app.route('/api/admin/veritabani-sifirla', methods=['POST'])
@admin_required
def veritabani_sifirla_api():
    try:
        vardiya.veritabani_sifirla()
        return jsonify({
            'success': True,
            'message': 'Veritabanı başarıyla sıfırlandı! Vardiyalar ve müsaitlikler silindi. Personel bilgileri korundu. Yeni hafta için hazır.'
        })
    except Exception as e:
        import traceback
        print(f"Veritabanı sıfırlama hatası: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        }), 500

# API: Personelleri getir
@app.route('/api/personeller', methods=['GET'])
@admin_required
def personeller_api():
    try:
        personeller = vardiya.veritabanindan_personelleri_al()
        return jsonify({
            'success': True,
            'personeller': personeller
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        }), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
