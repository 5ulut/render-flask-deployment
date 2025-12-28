const GUNLER = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'];
const ROLLER = {
    'Barista': { icon: '☕', color: '#8b4513' },
    'Garson': { icon: '🍽️', color: '#28a745' },
    'Mutfak': { icon: '👨‍🍳', color: '#ffc107' }
};

// Tab yönetimi
const tabButtons = document.querySelectorAll('.tab-btn');
const tabContents = document.querySelectorAll('.tab-content');

tabButtons.forEach(btn => {
    btn.addEventListener('click', () => {
        const tabName = btn.dataset.tab;
        
        // Tüm tabları deaktif et
        tabButtons.forEach(b => b.classList.remove('active'));
        tabContents.forEach(c => c.classList.remove('active'));
        
        // Seçili tabı aktif et
        btn.classList.add('active');
        document.getElementById(`tab${tabName.charAt(0).toUpperCase() + tabName.slice(1)}`).classList.add('active');
        
        // Tab içeriğini yükle
        if (tabName === 'musaitlikler') {
            musaitlikleriYukle();
        } else if (tabName === 'vardiya') {
            programiYukle();
        }
    });
});

// Müsaitlikler Tab
const btnYenile = document.getElementById('btnYenile');
const musaitlikContainer = document.getElementById('musaitlikContainer');
const btnPersonelGorunum = document.getElementById('btnPersonelGorunum');
const btnGunGorunum = document.getElementById('btnGunGorunum');

let mevcutGorunum = 'personel'; // 'personel' veya 'gun'
let musaitlikVerisi = {};

btnYenile.addEventListener('click', musaitlikleriYukle);

// Görünüm değiştirme
btnPersonelGorunum.addEventListener('click', () => {
    mevcutGorunum = 'personel';
    btnPersonelGorunum.classList.add('active');
    btnGunGorunum.classList.remove('active');
    musaitlikleriGoster(musaitlikVerisi);
});

btnGunGorunum.addEventListener('click', () => {
    mevcutGorunum = 'gun';
    btnGunGorunum.classList.add('active');
    btnPersonelGorunum.classList.remove('active');
    musaitlikleriGoster(musaitlikVerisi);
});

async function musaitlikleriYukle() {
    showLoading(true);
    
    try {
        const response = await fetch('/api/admin/musaitlikler');
        const data = await response.json();
        
        if (data.success) {
            musaitlikVerisi = data.musaitlikler;
            musaitlikleriGoster(musaitlikVerisi);
        } else {
            showMessage(data.message || 'Müsaitlikler yüklenemedi!', 'error');
        }
    } catch (error) {
        showMessage('Sunucuya bağlanılamadı: ' + error.message, 'error');
    } finally {
        showLoading(false);
    }
}

function musaitlikleriGoster(musaitlikler) {
    // DocumentFragment kullanarak DOM manipülasyonunu optimize et
    const fragment = document.createDocumentFragment();
    
    if (Object.keys(musaitlikler).length === 0) {
        const emptyDiv = document.createElement('div');
        emptyDiv.className = 'empty-state';
        emptyDiv.innerHTML = `
            <div class="empty-state-icon">📋</div>
            <div class="empty-state-text">Henüz müsaitlik kaydı yok.</div>
        `;
        fragment.appendChild(emptyDiv);
        musaitlikContainer.innerHTML = '';
        musaitlikContainer.appendChild(fragment);
        return;
    }
    
    if (mevcutGorunum === 'personel') {
        musaitlikleriPersonelBazliGoster(musaitlikler, fragment);
    } else {
        musaitlikleriGunBazliGoster(musaitlikler, fragment);
    }
    
    // Tek seferde DOM'a ekle
    musaitlikContainer.innerHTML = '';
    musaitlikContainer.appendChild(fragment);
    
    // Event delegation için accordion event'lerini ekle
    setupAccordionEvents();
}

// Personel bazlı görünüm (Accordion) - Performans optimizasyonu ile
function musaitlikleriPersonelBazliGoster(musaitlikler, fragment) {
    const personelListesi = Object.keys(musaitlikler).sort();
    
    personelListesi.forEach((username, index) => {
        const personelSection = document.createElement('div');
        personelSection.className = 'personel-section accordion-item';
        personelSection.dataset.personel = username;
        
        // Bu personelin müsait olduğu gün sayısını hesapla
        let musaitGunSayisi = 0;
        GUNLER.forEach(gun => {
            const gunMusaitlikler = musaitlikler[username][gun] || [];
            if (gunMusaitlikler.length > 0) {
                musaitGunSayisi++;
            }
        });
        
        const personelHeader = document.createElement('div');
        personelHeader.className = 'personel-header accordion-header';
        personelHeader.innerHTML = `
            <span class="personel-title-text">👤 ${username}</span>
            <span class="gun-count">${musaitGunSayisi} gün müsait</span>
            <span class="accordion-icon">▼</span>
        `;
        
        personelSection.appendChild(personelHeader);
        
        const personelContent = document.createElement('div');
        personelContent.className = 'personel-content accordion-content';
        
        GUNLER.forEach(gun => {
            const gunSubsection = document.createElement('div');
            gunSubsection.className = 'gun-subsection';
            
            const gunTitle = document.createElement('div');
            gunTitle.className = 'gun-title';
            gunTitle.textContent = gun;
            gunSubsection.appendChild(gunTitle);
            
            const vardiyaTags = document.createElement('div');
            vardiyaTags.className = 'vardiya-tags';
            
            const gunMusaitlikler = musaitlikler[username][gun] || [];
            if (gunMusaitlikler.length > 0) {
                gunMusaitlikler.forEach(vardiya => {
                    const tag = document.createElement('span');
                    tag.className = 'vardiya-tag';
                    tag.textContent = vardiya;
                    vardiyaTags.appendChild(tag);
                });
            } else {
                const tag = document.createElement('span');
                tag.className = 'vardiya-tag empty';
                tag.textContent = 'Müsaitlik yok';
                vardiyaTags.appendChild(tag);
            }
            
            gunSubsection.appendChild(vardiyaTags);
            personelContent.appendChild(gunSubsection);
        });
        
        personelSection.appendChild(personelContent);
        fragment.appendChild(personelSection);
        
        // İlk personeli varsayılan olarak açık yap (opsiyonel)
        if (index === 0) {
            personelSection.classList.add('active');
            personelHeader.querySelector('.accordion-icon').textContent = '▲';
        }
    });
}

// Gün bazlı görünüm (Accordion) - Vardiya saatlerine göre - Performans optimizasyonu ile
function musaitlikleriGunBazliGoster(musaitlikler, fragment) {
    // Tüm olası vardiya saatlerini al
    const tumVardiyalar = [
        '8:30-17:30',
        '12:00-23:00',
        '13:00-23:00',
        '14:00-23:00',
        '15:00-23:00',
        '16:00-23:00'
    ];
    
    GUNLER.forEach((gun, index) => {
        const gunSection = document.createElement('div');
        gunSection.className = 'gun-section accordion-item';
        gunSection.dataset.gun = gun;
        
        // Bu gün için her vardiya saatinde müsait olan personelleri bul
        const vardiyaPersoneller = {};
        
        tumVardiyalar.forEach(vardiya => {
            const musaitPersoneller = [];
            Object.keys(musaitlikler).forEach(username => {
                const gunMusaitlikler = musaitlikler[username][gun] || [];
                if (gunMusaitlikler.includes(vardiya)) {
                    musaitPersoneller.push(username);
                }
            });
            if (musaitPersoneller.length > 0) {
                vardiyaPersoneller[vardiya] = musaitPersoneller.sort();
            }
        });
        
        // Vardiya sayısını göster
        const vardiyaSayisi = Object.keys(vardiyaPersoneller).length;
        
        const gunHeader = document.createElement('div');
        gunHeader.className = 'gun-header accordion-header';
        gunHeader.innerHTML = `
            <span class="gun-title-text">${gun}</span>
            <span class="personel-count">${vardiyaSayisi} vardiya</span>
            <span class="accordion-icon">▼</span>
        `;
        
        gunSection.appendChild(gunHeader);
        
        const gunContent = document.createElement('div');
        gunContent.className = 'gun-content accordion-content';
        
        if (vardiyaSayisi === 0) {
            const emptyDiv = document.createElement('div');
            emptyDiv.className = 'empty-day';
            emptyDiv.textContent = 'Bu gün için müsaitlik kaydı yok.';
            gunContent.appendChild(emptyDiv);
        } else {
            // Vardiyaları saat sırasına göre sırala
            const sortedVardiyalar = Object.keys(vardiyaPersoneller).sort((a, b) => {
                const timeA = a.split('-')[0].replace(':', '');
                const timeB = b.split('-')[0].replace(':', '');
                return timeA.localeCompare(timeB);
            });
            
            sortedVardiyalar.forEach(vardiya => {
                const vardiyaDiv = document.createElement('div');
                vardiyaDiv.className = 'vardiya-item-gun';
                
                const vardiyaHeader = document.createElement('div');
                vardiyaHeader.className = 'vardiya-header-gun';
                vardiyaHeader.innerHTML = `
                    <span class="vardiya-saat-text">🕐 ${vardiya}</span>
                    <span class="personel-count-small">${vardiyaPersoneller[vardiya].length} kişi</span>
                `;
                vardiyaDiv.appendChild(vardiyaHeader);
                
                const personelList = document.createElement('div');
                personelList.className = 'personel-list-gun';
                
                vardiyaPersoneller[vardiya].forEach(username => {
                    const personelTag = document.createElement('span');
                    personelTag.className = 'personel-tag';
                    personelTag.textContent = `👤 ${username}`;
                    personelList.appendChild(personelTag);
                });
                
                vardiyaDiv.appendChild(personelList);
                gunContent.appendChild(vardiyaDiv);
            });
        }
        
        gunSection.appendChild(gunContent);
        fragment.appendChild(gunSection);
        
        // İlk günü varsayılan olarak açık yap (opsiyonel)
        if (index === 0) {
            gunSection.classList.add('active');
            gunHeader.querySelector('.accordion-icon').textContent = '▲';
        }
    });
}

// Event delegation ile accordion event'lerini yönet (performans için)
function setupAccordionEvents() {
    musaitlikContainer.addEventListener('click', (event) => {
        const accordionHeader = event.target.closest('.accordion-header');
        if (!accordionHeader) return;
        
        const accordionItem = accordionHeader.closest('.accordion-item');
        if (!accordionItem) return;
        
        accordionItem.classList.toggle('active');
        const icon = accordionHeader.querySelector('.accordion-icon');
        if (icon) {
            icon.textContent = accordionItem.classList.contains('active') ? '▲' : '▼';
        }
    });
}

// Vardiya Programı Tab
const btnVardiyaOlustur = document.getElementById('btnVardiyaOlustur');
const btnExcelIndir = document.getElementById('btnExcelIndir');
const btnMusaitlikExcelIndir = document.getElementById('btnMusaitlikExcelIndir');
const btnProgramYenile = document.getElementById('btnProgramYenile');
const btnVeritabaniSifirla = document.getElementById('btnVeritabaniSifirla');
const programContainer = document.getElementById('programContainer');
const loading = document.getElementById('loading');
const message = document.getElementById('message');

btnVardiyaOlustur.addEventListener('click', vardiyaOlustur);
btnExcelIndir.addEventListener('click', excelIndir);
btnMusaitlikExcelIndir.addEventListener('click', musaitlikExcelIndir);
btnProgramYenile.addEventListener('click', programiYukle);
btnVeritabaniSifirla.addEventListener('click', veritabaniSifirla);

// Sayfa yüklendiğinde programı yükle
document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('tabVardiya').classList.contains('active')) {
        programiYukle();
    }
});

async function vardiyaOlustur() {
    showLoading(true);
    hideMessage();
    
    try {
        const response = await fetch('/api/admin/vardiya-olustur', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        const data = await response.json();
        
        if (data.success) {
            showMessage('Vardiya programı başarıyla oluşturuldu!', 'success');
            programiGoster(data.program);
        } else {
            showMessage(data.message || 'Vardiya programı oluşturulamadı!', 'error');
        }
    } catch (error) {
        showMessage('Sunucuya bağlanılamadı: ' + error.message, 'error');
    } finally {
        showLoading(false);
    }
}

async function programiYukle() {
    showLoading(true);
    hideMessage();
    
    try {
        const response = await fetch('/api/vardiya-programi');
        const data = await response.json();
        
        if (data.success) {
            if (Object.keys(data.program).length > 0 && 
                Object.values(data.program).some(gun => gun.length > 0)) {
                programiGoster(data.program);
            } else {
                showEmptyState();
            }
        } else {
            showMessage(data.message || 'Program yüklenemedi!', 'error');
            showEmptyState();
        }
    } catch (error) {
        showMessage('Sunucuya bağlanılamadı: ' + error.message, 'error');
        showEmptyState();
    } finally {
        showLoading(false);
    }
}

function programiGoster(program) {
    // DocumentFragment kullanarak DOM manipülasyonunu optimize et
    const fragment = document.createDocumentFragment();
    
    GUNLER.forEach(gun => {
        const gunVardiyalari = program[gun] || [];
        
        if (gunVardiyalari.length === 0) {
            return;
        }
        
        const roleGore = {};
        gunVardiyalari.forEach(vardiya => {
            const rol = vardiya.rol;
            if (!roleGore[rol]) {
                roleGore[rol] = [];
            }
            roleGore[rol].push(vardiya);
        });
        
        const gunSection = document.createElement('div');
        gunSection.className = 'gun-section';
        
        const gunHeader = document.createElement('div');
        gunHeader.className = 'gun-header';
        gunHeader.textContent = gun;
        gunSection.appendChild(gunHeader);
        
        const gunContent = document.createElement('div');
        gunContent.className = 'gun-content';
        
        Object.keys(ROLLER).forEach(rol => {
            if (!roleGore[rol] || roleGore[rol].length === 0) {
                return;
            }
            
            const rolGroup = document.createElement('div');
            rolGroup.className = `rol-group rol-${rol.toLowerCase()}`;
            
            const rolTitle = document.createElement('div');
            rolTitle.className = 'rol-title';
            rolTitle.innerHTML = `<span class="rol-icon">${ROLLER[rol].icon}</span> ${rol}`;
            rolGroup.appendChild(rolTitle);
            
            const vardiyaList = document.createElement('div');
            vardiyaList.className = 'vardiya-list';
            
            const sortedVardiyalar = roleGore[rol].sort((a, b) => {
                const timeA = a.baslangic.replace(':', '');
                const timeB = b.baslangic.replace(':', '');
                return timeA.localeCompare(timeB);
            });
            
            sortedVardiyalar.forEach(vardiya => {
                const vardiyaItem = document.createElement('div');
                vardiyaItem.className = 'vardiya-item';
                
                if (vardiya.personel === 'Eksik') {
                    vardiyaItem.classList.add('eksik');
                }
                
                const personelDiv = document.createElement('div');
                personelDiv.className = `vardiya-personel ${vardiya.personel === 'Eksik' ? 'eksik' : ''}`;
                personelDiv.textContent = vardiya.personel;
                vardiyaItem.appendChild(personelDiv);
                
                const saatDiv = document.createElement('div');
                saatDiv.className = 'vardiya-saat';
                saatDiv.textContent = `${vardiya.baslangic} - ${vardiya.bitis}`;
                vardiyaItem.appendChild(saatDiv);
                
                vardiyaList.appendChild(vardiyaItem);
            });
            
            rolGroup.appendChild(vardiyaList);
            gunContent.appendChild(rolGroup);
        });
        
        gunSection.appendChild(gunContent);
        fragment.appendChild(gunSection);
    });
    
    // Tek seferde DOM'a ekle
    programContainer.innerHTML = '';
    if (fragment.children.length === 0) {
        showEmptyState();
    } else {
        programContainer.appendChild(fragment);
    }
}

function showEmptyState() {
    programContainer.innerHTML = `
        <div class="empty-state">
            <div class="empty-state-icon">📅</div>
            <div class="empty-state-text">
                Henüz vardiya programı oluşturulmamış.<br>
                "Vardiya Programı Oluştur" butonuna tıklayarak başlayın.
            </div>
        </div>
    `;
}

async function excelIndir() {
    try {
        showMessage('Vardiya programı Excel dosyası indiriliyor...', 'success');
        window.location.href = '/api/download-excel';
    } catch (error) {
        showMessage('Excel indirme hatası: ' + error.message, 'error');
    }
}

async function musaitlikExcelIndir() {
    try {
        showLoading(true);
        showMessage('Müsaitlik Excel dosyası oluşturuluyor...', 'success');
        
        // Önce dosyayı oluştur, sonra indir
        const response = await fetch('/api/download-musaitlik-excel');
        
        if (response.ok) {
            // Dosyayı blob olarak al
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'personel_musaitlikleri.xlsx';
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
            
            showMessage('✅ Müsaitlik Excel dosyası başarıyla indirildi!', 'success');
        } else {
            const data = await response.json();
            showMessage('❌ ' + (data.message || 'Excel dosyası oluşturulamadı!'), 'error');
        }
    } catch (error) {
        showMessage('❌ Excel indirme hatası: ' + error.message, 'error');
    } finally {
        showLoading(false);
    }
}

async function veritabaniSifirla() {
    // Onay mesajı göster
    const onay = confirm(
        '⚠️ UYARI: Bu işlem aşağıdaki verileri SİLECEKTİR!\n\n' +
        '• Tüm vardiya programı kayıtları\n' +
        '• Tüm personel müsaitlik kayıtları\n\n' +
        '✅ KORUNACAK:\n' +
        '• Personel bilgileri (users tablosu)\n\n' +
        'Bu işlem geri alınamaz. Devam etmek istediğinize emin misiniz?'
    );
    
    if (!onay) {
        return;
    }
    
    // İkinci onay (çift kontrol)
    const ikinciOnay = confirm(
        '⚠️ SON UYARI!\n\n' +
        'Tüm vardiya programları ve personel müsaitlikleri silinecek.\n' +
        'Sadece personel bilgileri (isim, şifre, roller) korunacak.\n\n' +
        'Kesinlikle devam etmek istiyor musunuz?'
    );
    
    if (!ikinciOnay) {
        return;
    }
    
    showLoading(true);
    hideMessage();
    
    try {
        const response = await fetch('/api/admin/veritabani-sifirla', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        const data = await response.json();
        
        if (data.success) {
            showMessage('✅ ' + data.message, 'success');
            // Programı ve müsaitlikleri yenile (boş gösterilecek)
            setTimeout(() => {
                programiYukle();
                // Eğer müsaitlikler sekmesi aktifse onu da yenile
                if (document.getElementById('tabMusaitlikler').classList.contains('active')) {
                    musaitlikleriYukle();
                }
            }, 1000);
        } else {
            showMessage('❌ ' + (data.message || 'Veritabanı sıfırlanamadı!'), 'error');
        }
    } catch (error) {
        showMessage('❌ Sunucuya bağlanılamadı: ' + error.message, 'error');
    } finally {
        showLoading(false);
    }
}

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

