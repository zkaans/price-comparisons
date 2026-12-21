
import { useState, type FormEvent } from 'react'
import { login as apiLogin, register as apiRegister } from './client'
import './Auth.css'

type AuthProps = {
  initialMode?: 'login' | 'register'
  onBack: () => void
  onLogin: () => void
}

function Auth({ initialMode = 'login', onBack, onLogin }: AuthProps) {
  const [isLogin, setIsLogin] = useState(initialMode !== 'register')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [feedback, setFeedback] = useState<{ type: 'error' | 'success'; text: string } | null>(null)

  const switchMode = (loginMode: boolean) => {
    setIsLogin(loginMode)
    setFeedback(null)
  }

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setFeedback(null)

    if (password.length < 10) {
      setFeedback({ type: 'error', text: 'Şifre en az 10 karakter olmalıdır.' })
      return
    }

    const normalizedEmail = email.trim().toLowerCase()

    setLoading(true)

    try {
      if (isLogin) {
        await apiLogin(normalizedEmail, password)
        onLogin()
      } else {
        await apiRegister(normalizedEmail, password)
        setIsLogin(true)
        setEmail(normalizedEmail)
        setPassword('')
        setFeedback({ type: 'success', text: 'Kayıt başarılı! Şimdi giriş yapabilirsiniz.' })
      }
    } catch (error) {
      setFeedback({
        type: 'error',
        text: error instanceof Error ? error.message : 'Bir hata oluştu. Tekrar deneyin.'
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      <button className="auth-back" onClick={onBack}>
        ← Ana Sayfaya Dön
      </button>

      <div className="auth-container">
        <div className="auth-brand">
          <div className="auth-logo">P</div>
          <h2>
            Price<span>Wise</span>
          </h2>
          <p>Akıllı alışverişin yeni adresi.</p>
        </div>

        <div className="auth-card">
          <div className="auth-tabs">
            <button
              className={isLogin ? 'selected' : ''}
              onClick={() => switchMode(true)}
              type="button"
            >
              Giriş Yap
            </button>

            <button
              className={!isLogin ? 'selected' : ''}
              onClick={() => switchMode(false)}
              type="button"
            >
              Kayıt Ol
            </button>
          </div>

          <h1>
            {isLogin ? 'Tekrar Hoş Geldin!' : 'Hesap Oluştur'}
          </h1>

          <p className="auth-subtitle">
            {isLogin
              ? 'Hesabına giriş yaparak devam et.'
              : 'PriceWise dünyasına katıl.'}
          </p>

          <form onSubmit={handleSubmit}>
            {feedback && (
              <p className={`auth-feedback ${feedback.type}`}>{feedback.text}</p>
            )}
            <div className="auth-field">
              <label>E-posta Adresi</label>
              <input
                type="email"
                placeholder="ornek@mail.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="auth-field">
              <label>Şifre</label>
              <input
                type="password"
                placeholder="En az 10 karakter"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={10}
                required
              />
            </div>

            <button
              className="auth-submit"
              type="submit"
              disabled={loading}
            >
              {loading
                ? 'Lütfen bekleyin...'
                : isLogin
                  ? 'Giriş Yap'
                  : 'Hesap Oluştur'}
            </button>
          </form>

          <div className="auth-switch">
            {isLogin
              ? 'Henüz hesabın yok mu?'
              : 'Zaten hesabın var mı?'}

            <button
              onClick={() => switchMode(!isLogin)}
              type="button"
            >
              {isLogin ? 'Kayıt Ol' : 'Giriş Yap'}
            </button>
          </div>
        </div>

        <p className="auth-footer">
          © 2026 PriceWise. Tüm hakları saklıdır.
        </p>
      </div>
    </div>
  )
}

export default Auth
