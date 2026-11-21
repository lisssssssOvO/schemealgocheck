import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import api, { TOKEN_KEY } from '../api/client.js'

export default function LoginPage() {
  const navigate = useNavigate()

  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      const response = await api.post('/auth/login', { login, password })
      localStorage.setItem(TOKEN_KEY, response.data.access_token)
      navigate('/dashboard', { replace: true })
    } catch (err) {
      // Сообщение сервера полезнее общего «что-то пошло не так».
      setError(
        err.response?.data?.detail ?? 'Не удалось войти. Проверьте подключение.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      <form className="card auth-form" onSubmit={handleSubmit}>
        <h1 className="card-title">Вход</h1>
        <p className="card-subtitle">Схемы алгоритмов по ГОСТ 19.701-90</p>

        {error && <div className="alert alert-error">{error}</div>}

        <label className="field">
          <span className="field-label">Логин</span>
          <input
            className="input"
            type="text"
            value={login}
            onChange={(event) => setLogin(event.target.value)}
            autoComplete="username"
            required
            minLength={3}
            maxLength={64}
          />
        </label>

        <label className="field">
          <span className="field-label">Пароль</span>
          <input
            className="input"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
            required
            minLength={6}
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
