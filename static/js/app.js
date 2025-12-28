// API Base URL
const API_BASE = '';

// DOM Elementleri
const btnOlustur = document.getElementById('btnOlustur');
const btnYenile = document.getElementById('btnYenile');
const loading = document.getElementById('loading');
const message = document.getElementById('message');
const programContainer = document.getElementById('programContainer');

// Günler ve roller
const GUNLER = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'];
const ROLLER = {
    'Barista': { icon: '☕', color: '#8b4513' },
    'Garson': { icon: '🍽️', color: '#28a745' },
    'Mutfak': { icon: '👨‍🍳', color: '#ffc107' }
};

// Event Listeners
btnOlustur.addEventListener('click', vardiyaOlustur);
btnYenile.addEventListener('click', programiYukle);

// Sayfa yüklendiğinde programı getir
document.addEventListener('DOMContentLoaded', () => {
    programiYukle();
});

// Vardiya programı oluştur
async function vardiyaOlustur() {
    showLoading(true);
    hideMessage();

    try {
        const response = await fetch(`${API_BASE}/api/vardiya-olustur`, {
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
            showMessage(data.message || 'Bir hata oluştu!', 'error');
        }
    } catch (error) {
        showMessage('Sunucuya bağlanılamadı: ' + error.message, 'error');
    } finally {
        showLoading(false);
    }
}

// Programı yükle
async function programiYukle() {
    showLoading(true);
    hideMessage();

    try {
        const response = await fetch(`${API_BASE}/api/vardiya-programi`);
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

// Programı göster
function programiGoster(program) {
    programContainer.innerHTML = '';

    // Her gün için bölüm oluştur
    GUNLER.forEach(gun => {
        const gunVardiyalari = program[gun] || [];
        
        if (gunVardiyalari.length === 0) {
            return; // Boş günleri gösterme
        }

        // Role göre grupla
        const roleGore = {};
        gunVardiyalari.forEach(vardiya => {
            const rol = vardiya.rol;
            if (!roleGore[rol]) {
                roleGore[rol] = [];
            }
            roleGore[rol].push(vardiya);
        });

        // Gün bölümü oluştur
        const gunSection = document.createElement('div');
        gunSection.className = 'gun-section';

        const gunHeader = document.createElement('div');
        gunHeader.className = 'gun-header';
        gunHeader.textContent = gun;
        gunSection.appendChild(gunHeader);

        const gunContent = document.createElement('div');
        gunContent.className = 'gun-content';

        // Her rol için grup oluştur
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

            // Vardiyaları saat sırasına göre sırala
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
        programContainer.appendChild(gunSection);
    });

    // Eğer hiç program yoksa
    if (programContainer.children.length === 0) {
        showEmptyState();
    }
}

// Boş durum göster
function showEmptyState() {
    programContainer.innerHTML = `
        <div class="empty-state">
            <div class="empty-state-icon">📅</div>
            <div class="empty-state-text">
                Henüz vardiya programı oluşturulmamış.<br>
                "Yeni Vardiya Programı Oluştur" butonuna tıklayarak başlayın.
            </div>
        </div>
    `;
}

// Loading göster/gizle
function showLoading(show) {
    if (show) {
        loading.classList.remove('hidden');
    } else {
        loading.classList.add('hidden');
    }
}

// Mesaj göster
function showMessage(text, type = 'success') {
    message.textContent = text;
    message.className = `message show ${type}`;
    
    // 5 saniye sonra otomatik gizle
    setTimeout(() => {
        hideMessage();
    }, 5000);
}

// Mesaj gizle
function hideMessage() {
    message.classList.remove('show');
}

