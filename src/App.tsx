import { useEffect, useState } from 'react'
import './App.css'
import Auth from './Auth'
import Dashboard from './Dashboard'
import { hasToken, logout, me } from './client'

function App() {
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')
  const [showAuth, setShowAuth] = useState(false)
  const [showDashboard, setShowDashboard] = useState(() => hasToken())

  useEffect(() => {
    if (!hasToken()) return
    me().catch(() => {
      logout()
      setShowDashboard(false)
    })
  }, [])

  const openAuth = (mode: 'login' | 'register') => {
    if (window.location.hash) {
      window.history.replaceState(null, '', window.location.pathname + window.location.search)
    }
    setAuthMode(mode)
    setShowAuth(true)
  }

  if (showDashboard) {
    return (
      <Dashboard
        onLogout={() => {
          setShowDashboard(false)
          openAuth('login')
        }}
      />
    )
  }

  if (showAuth) {
    return (
      <Auth
        initialMode={authMode}
        onBack={() => setShowAuth(false)}
        onLogin={() => {
          setShowAuth(false)
          setShowDashboard(true)
        }}
      />
    )
  }

  return (
    <div className="app">
      <header className="navbar">
        <div className="nav-container">
          <a className="logo" href="#anasayfa">
            <span className="logo-icon">P</span>
            <span>
              Price<span className="logo-highlight">Wise</span>
            </span>
          </a>

          <nav className="nav-links">
            <a href="#anasayfa">Ana Sayfa</a>
            <a href="#hakkimizda">Özellikler</a>
          </nav>

          <div className="nav-buttons">
            <button
              className="login-button"
              type="button"
              onClick={() => openAuth('login')}
            >
              Giriş Yap
            </button>

            <button
              className="register-button"
              type="button"
              onClick={() => openAuth('register')}
            >
              Ücretsiz Kayıt Ol
            </button>
          </div>
        </div>
      </header>

      <main>
        <section className="hero" id="anasayfa">
          <div className="hero-content">
            <h1>
              En iyi ürünü,
              <br />
              <span>en iyi fiyata</span> bul.
            </h1>

            <p className="hero-description">
              Mağaza fiyatlarını anlık karşılaştır, canlı Google Shopping
              sonuçlarını takibe al ve hedef fiyata düştüğünde anında bildirim
              al.
            </p>

            <div className="hero-cta">
              <button
                className="register-button"
                type="button"
                onClick={() => openAuth('register')}
              >
                Ücretsiz Hesap Oluştur
              </button>
              <button
                className="hero-secondary-button"
                type="button"
                onClick={() => openAuth('login')}
              >
                Giriş Yap
              </button>
            </div>
          </div>

          <div className="hero-decoration">
            <div className="decoration-circle circle-one"></div>
            <div className="decoration-circle circle-two"></div>

            <div className="price-card">
              <span className="price-card-icon">↗</span>
              <div>
                <strong>Akıllı Fiyat Takibi</strong>
                <p>Gerçek mağaza fiyatlarını anlık karşılaştır.</p>
              </div>
            </div>

            <div className="hero-stat">
              <span>✓</span>
              Canlı fiyat alarmı & geçmiş analizi
            </div>
          </div>
        </section>

        <section className="advantages" id="hakkimizda">
          <div className="advantage">
            <span>⌕</span>
            <h3>Canlı Mağaza Araması</h3>
            <p>
              Anlık mağaza fiyatlarını tara, beğendiğin ürünü tek tıkla takip
              listene ekle.
            </p>
          </div>

          <div className="advantage">
            <span>⇄</span>
            <h3>Fiyat Karşılaştırma</h3>
            <p>
              Farklı mağazaların güncel fiyatlarını ve en ucuza göre yüzde
              farkını yan yana gör.
            </p>
          </div>

          <div className="advantage">
            <span>₺</span>
            <h3>Hedef Fiyat Alarmı</h3>
            <p>
              İstediğin hedef fiyatı belirle, ürün o fiyata indiğinde canlı
              bildirim al.
            </p>
          </div>
        </section>
      </main>

      <footer className="footer">
        <div className="logo">
          <span className="logo-icon">P</span>
          <span>
            Price<span className="logo-highlight">Wise</span>
          </span>
        </div>
        <p>© 2026 PriceWise. Akıllı fiyat karşılaştırma platformu.</p>
      </footer>
    </div>
  )
}

export default App
