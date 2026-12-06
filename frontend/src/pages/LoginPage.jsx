import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import api, { TOKEN_KEY } from '../api/client.js'
import { EMAIL_HINT, normalizeEmail } from '../lib/authValidation.js'

// форма входа
export default function LoginPage() {
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  // логинит и сохраняет токен
  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      // Формат не проверяем: под старым аккаунтом может быть любой
      // логин. Решение принимает сервер.
      const response = await api.post('/auth/login', {
        email: normalizeEmail(email),
        password,
      })
      localStorage.setItem(TOKEN_KEY, response.data.access_token)
      navigate('/dashboard', { replace: true })
    } catch (err) {
      setError(
        err.response?.data?.detail ?? 'Не удалось войти. Проверьте подключение.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      <form className="card auth-form" onSubmit={handleSubmit} noValidate>
        <h1 className="card-title">Вход</h1>
        <p className="card-subtitle">Схемы алгоритмов по ГОСТ 19.701-90</p>

        <label className="field">
          <span className="field-label">Email</span>
          <input
            className="input"
            type="text"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="username"
            placeholder={EMAIL_HINT}
            maxLength={64}
          />
          {error && (
            <span className="field-hint field-hint--error">{error}</span>
          )}
        </label>

        <label className="field">
          <span className="field-label">Пароль</span>
          <input
            className="input"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
            maxLength={72}
          />
        </label>

        <button className="button button-primary" type="submit" disabled={loading}>
          {loading ? 'Вход…' : 'Войти'}
        </button>

        <p className="form-footer">
          Нет аккаунта? <Link to="/register">Зарегистрироваться</Link>
        </p>
      </form>
    </div>
  )
}
