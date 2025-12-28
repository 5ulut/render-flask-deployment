// Vardiya-rol eşleştirmesi
const VARDIYA_ROLLER = {
    '8:30-17:30': ['Garson', 'Mutfak'],
    '12:00-23:00': ['Garson'],
    '13:00-23:00': ['Barista', 'Mutfak'],
    '14:00-23:00': ['Garson'],
    '15:00-23:00': ['Mutfak'],
    '16:00-23:00': ['Garson']
};

const GUNLER = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'];

const btnKaydet = document.getElementById('btnKaydet');
const loading = document.getElementById('loading');
const message = document.getElementById('message');
const musaitlikContainer = document.getElementById('musaitlikContainer');

let seciliMusaitlikler = {};
let kaydetmeTimer = null;
let kullaniciRolleri = [];

// Sayfa yüklendiğinde kullanıcı bilgilerini ve müsaitlikleri yükle
document.addEventListener('DOMContentLoaded', async () => {
    await kullaniciBilgileriniYukle();
    await musaitlikleriYukle();
});

// Kullanıcı bilgilerini yükle
async function kullaniciBilgileriniYukle() {
    try {
        const response = await fetch('/api/personel/bilgi');
        const data = await response.json();
        
        if (data.success) {
            kullaniciRolleri = data.roller || [];
        }
    } catch (error) {
        console.error('Kullanıcı bilgileri yüklenemedi:', error);
    }
}

// Vardiyanın kullanıcının rollerine uygun olup olmadığını kontrol et
function vardiyaUygunMu(vardiya) {
    if (kullaniciRolleri.length === 0) {
        return false; // Rol yoksa hiçbir vardiyayı seçemesin
    }
    
    const vardiyaRolleri = VARDIYA_ROLLER[vardiya] || [];
    // Kullanıcının en az bir rolü bu vardiyaya uygun olmalı
    return kullaniciRolleri.some(rol => vardiyaRolleri.includes(rol));
}

// Müsaitlikleri yükle
async function musaitlikleriYukle() {
    showLoading(true);
    
    try {
        const response = await fetch('/api/personel/musaitlik');
        const data = await response.json();
        
        if (data.success) {
            seciliMusaitlikler = data.musaitlikler || {};
            musaitlikleriGoster();
        } else {
            showMessage(data.message || 'Müsaitlikler yüklenemedi!', 'error');
        }
    } catch (error) {
        showMessage('Sunucuya bağlanılamadı: ' + error.message, 'error');
    } finally {
        showLoading(false);
    }
}

// Müsaitlikleri göster (performans optimizasyonu ile)
function musaitlikleriGoster() {
    // DocumentFragment kullanarak DOM manipülasyonunu optimize et
    const fragment = document.createDocumentFragment();
    
    GUNLER.forEach(gun => {
        const gunSection = document.createElement('div');
        gunSection.className = 'gun-section';
        
        const gunHeader = document.createElement('div');
        gunHeader.className = 'gun-header';
        gunHeader.textContent = gun;
        gunSection.appendChild(gunHeader);
        
        const gunContent = document.createElement('div');
        gunContent.className = 'gun-content';
        
        const vardiyaGrid = document.createElement('div');
        vardiyaGrid.className = 'vardiya-grid';
        
        // Tüm vardiya saatlerini al
        Object.keys(VARDIYA_ROLLER).forEach(vardiya => {
            const checkboxDiv = document.createElement('div');
            checkboxDiv.className = 'vardiya-checkbox';
            
            // Bu vardiya kullanıcının rollerine uygun mu?
            const uygun = vardiyaUygunMu(vardiya);
            
            if (!uygun) {
                checkboxDiv.classList.add('disabled');
                checkboxDiv.style.opacity = '0.5';
                checkboxDiv.style.cursor = 'not-allowed';
            }
            
            const checkbox = document.createElement('input');
            checkbox.type = 'checkbox';
            checkbox.id = `${gun}-${vardiya}`;
            checkbox.value = vardiya;
            checkbox.disabled = !uygun;
            checkbox.dataset.gun = gun;
            checkbox.dataset.vardiya = vardiya;
            
            // Eğer bu vardiya seçiliyse işaretle
            if (seciliMusaitlikler[gun] && seciliMusaitlikler[gun].includes(vardiya)) {
                checkbox.checked = true;
                checkboxDiv.classList.add('checked');
            }
            
            const label = document.createElement('label');
            label.htmlFor = checkbox.id;
            label.textContent = vardiya;
            
            // Eğer uygun değilse tooltip ekle
            if (!uygun) {
                const vardiyaRolleri = VARDIYA_ROLLER[vardiya] || [];
                checkboxDiv.title = `Bu vardiya sadece ${vardiyaRolleri.join(', ')} rolü için geçerlidir.`;
            }
            
            checkboxDiv.appendChild(checkbox);
            checkboxDiv.appendChild(label);
            vardiyaGrid.appendChild(checkboxDiv);
        });
        
        gunContent.appendChild(vardiyaGrid);
        gunSection.appendChild(gunContent);
        fragment.appendChild(gunSection);
    });
    
    // Tek seferde DOM'a ekle (performans için)
    musaitlikContainer.innerHTML = '';
    musaitlikContainer.appendChild(fragment);
    
    // Event delegation kullan (performans için)
    musaitlikContainer.addEventListener('change', handleCheckboxChange);
}

// Event delegation ile checkbox değişikliklerini yönet
function handleCheckboxChange(event) {
    if (event.target.type !== 'checkbox') return;
    
    const checkbox = event.target;
    const gun = checkbox.dataset.gun;
    const vardiya = checkbox.dataset.vardiya;
    const checkboxDiv = checkbox.closest('.vardiya-checkbox');
    
    if (!gun || !vardiya) return;
    
    if (checkbox.checked) {
        checkboxDiv.classList.add('checked');
        if (!seciliMusaitlikler[gun]) {
            seciliMusaitlikler[gun] = [];
        }
        if (!seciliMusaitlikler[gun].includes(vardiya)) {
            seciliMusaitlikler[gun].push(vardiya);
        }
    } else {
        checkboxDiv.classList.remove('checked');
        if (seciliMusaitlikler[gun]) {
            seciliMusaitlikler[gun] = seciliMusaitlikler[gun].filter(v => v !== vardiya);
            if (seciliMusaitlikler[gun].length === 0) {
                delete seciliMusaitlikler[gun];
            }
        }
    }
    // Otomatik kaydet (debounce ile)
    otomatikKaydet();
}

// Otomatik kaydet (debounce ile - 1 saniye bekle, performans için throttling)
let kaydetmeInProgress = false;

function otomatikKaydet() {
    // Önceki timer'ı iptal et
    if (kaydetmeTimer) {
        clearTimeout(kaydetmeTimer);
    }
    
    // 1 saniye sonra kaydet (sadece kayıt işlemi devam etmiyorsa)
    kaydetmeTimer = setTimeout(async () => {
        if (!kaydetmeInProgress) {
            kaydetmeInProgress = true;
            try {
                await musaitlikleriKaydet(false); // false = sessiz kaydet (mesaj gösterme)
            } finally {
                kaydetmeInProgress = false;
            }
        }
    }, 1000);
}

// Müsaitlikleri kaydet
async function musaitlikleriKaydet(showMessages = true) {
    if (showMessages) {
        showLoading(true);
        hideMessage();
    }
    
    try {
        const response = await fetch('/api/personel/musaitlik', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ musaitlikler: seciliMusaitlikler })
        });
        
        const data = await response.json();
        
        if (data.success) {
            if (showMessages) {
                showMessage('Müsaitlikler başarıyla kaydedildi!', 'success');
            } else {
                // Sessiz kaydetme başarılı - console'da log
                console.log('✅ Müsaitlikler otomatik olarak kaydedildi:', data.kayitli_musaitlikler || 'Başarılı');
            }
        } else {
            // Hata durumunda her zaman göster (sessiz olsa bile)
            console.error('❌ Kayıt hatası:', data.message);
            showMessage(data.message || 'Kayıt başarısız!', 'error');
        }
    } catch (error) {
        // Hata durumunda her zaman göster (sessiz olsa bile)
        console.error('Sunucu hatası:', error);
        showMessage('Sunucuya bağlanılamadı: ' + error.message, 'error');
    } finally {
        if (showMessages) {
            showLoading(false);
        }
    }
}

// Kaydet butonu
btnKaydet.addEventListener('click', async () => {
    await musaitlikleriKaydet(true);
});

function showLoading(show) {
    if (show) {
        loading.classList.remove('hidden');
    } else {
        loading.classList.add('hidden');
    }
}

function showMessage(text, type) {
    message.textContent = text;
    message.className = `message show ${type}`;
    setTimeout(() => hideMessage(), 5000);
}

function hideMessage() {
    message.classList.remove('show');
}

