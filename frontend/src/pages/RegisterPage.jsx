import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import api from '../api/client.js'

export default function RegisterPage() {
  const navigate = useNavigate()

  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    // Сервер проверит это же, но лишний запрос ни к чему.
    if (password.length < 6) {
      setError('Пароль должен содержать не меньше 6 символов')
      return
    }

    setLoading(true)

    try {
      await api.post('/auth/register', { login, password })
      navigate('/login', { replace: true })
    } catch (err) {
      setError(
        err.response?.data?.detail ?? 'Не удалось зарегистрироваться.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      <form className="card auth-form" onSubmit={handleSubmit}>
        <h1 className="card-title">Регистрация</h1>
        <p className="card-subtitle">Создайте аккаунт, чтобы сохранять схемы</p>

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
          <span className="field-hint">От 3 до 64 символов</span>
        </label>

        <label className="field">
          <span className="field-label">Пароль</span>
          <input
            className="input"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="new-password"
            required
            minLength={6}
            maxLength={72}
          />
          <span className="field-hint">Не меньше 6 символов</span>
        </label>

        <button className="button button-primary" type="submit" disabled={loading}>
          {loading ? 'Регистрация…' : 'Создать аккаунт'}
        </button>

        <p className="form-footer">
          Уже есть аккаунт? <Link to="/login">Войти</Link>
        </p>
      </form>
    </div>
  )
}
