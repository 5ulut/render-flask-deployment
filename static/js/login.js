const loginForm = document.getElementById('loginForm');
const loginMessage = document.getElementById('loginMessage');

loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    
    showMessage('Giriş yapılıyor...', 'success');
    
    try {
        const response = await fetch('/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ username, password })
        });
        
        const data = await response.json();
        
        if (data.success) {
            showMessage('Giriş başarılı! Yönlendiriliyorsunuz...', 'success');
            setTimeout(() => {
                if (data.role === 'admin') {
                    window.location.href = '/admin';
                } else {
                    window.location.href = '/personel';
                }
            }, 1000);
        } else {
            showMessage(data.message || 'Giriş başarısız!', 'error');
        }
    } catch (error) {
        showMessage('Sunucuya bağlanılamadı: ' + error.message, 'error');
    }
});

function showMessage(text, type) {
    loginMessage.textContent = text;
    loginMessage.className = `message show ${type}`;
}

