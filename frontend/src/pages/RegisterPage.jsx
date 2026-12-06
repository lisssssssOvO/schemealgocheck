import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import api from '../api/client.js'
import {
  EMAIL_ERROR,
  EMAIL_HINT,
  isValidEmail,
  normalizeEmail,
} from '../lib/authValidation.js'

// форма регистрации
export default function RegisterPage() {
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [passwordConfirm, setPasswordConfirm] = useState('')

  // Ошибки показываем только после попытки отправить форму (или ухода
  // из поля), а не на каждый символ.
  const [submitted, setSubmitted] = useState(false)
  const [emailTouched, setEmailTouched] = useState(false)
  // Ошибка, пришедшая с сервера: показываем под нужным полем.
  const [serverError, setServerError] = useState({ field: '', text: '' })
  const [loading, setLoading] = useState(false)

  // создаёт аккаунт и уводит на вход
  async function handleSubmit(event) {
    event.preventDefault()
    setSubmitted(true)
    setServerError({ field: '', text: '' })

    const check = validate()
    if (check.hasError) return

    setLoading(true)

    try {
      await api.post('/auth/register', {
        email: normalizeEmail(email),
        password,
        password_confirm: passwordConfirm,
      })
      navigate('/login', { replace: true })
    } catch (err) {
      setServerError(parseServerError(err))
    } finally {
      setLoading(false)
    }
  }

  // Считает ошибки по полям. Возвращает и флаг «есть ошибка».
  function validate() {
    const result = {
      email: '',
      password: '',
      passwordConfirm: '',
      hasError: false,
    }

    if (!isValidEmail(email)) {
      result.email = EMAIL_ERROR
      result.hasError = true
    } else if (serverError.field === 'email') {
      result.email = serverError.text
      result.hasError = true
    }

    if (String(password).length < 6) {
      result.password = 'Пароль должен содержать не меньше 6 символов'
      result.hasError = true
    } else if (serverError.field === 'password') {
      result.password = serverError.text
      result.hasError = true
    }

    if (password !== passwordConfirm) {
      result.passwordConfirm = 'Пароли не совпадают'
      result.hasError = true
    } else if (serverError.field === 'passwordConfirm') {
      result.passwordConfirm = serverError.text
      result.hasError = true
    }

    return result
  }

  const errors = validate()
  const showEmailError = (emailTouched || submitted) && errors.email
  const showPasswordError = submitted && errors.password
  const showConfirmError =
    (submitted || passwordConfirm.length > 0) && errors.passwordConfirm

  return (
    <div className="auth-page">
      <form className="card auth-form" onSubmit={handleSubmit} noValidate>
        <h1 className="card-title">Регистрация</h1>
        <p className="card-subtitle">Создайте аккаунт, чтобы сохранять схемы</p>

        <label className="field">
          <span className="field-label">Email</span>
          <input
            className={`input${showEmailError ? ' input--invalid' : ''}`}
            type="email"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value)
              if (serverError.field === 'email') {
                setServerError({ field: '', text: '' })
              }
            }}
            onBlur={() => setEmailTouched(true)}
            autoComplete="email"
            placeholder={EMAIL_HINT}
            maxLength={254}
          />
          {showEmailError && (
            <span className="field-hint field-hint--error">{errors.email}</span>
          )}
        </label>

        <label className="field">
          <span className="field-label">Пароль</span>
          <input
            className="input"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="new-password"
            minLength={6}
            maxLength={72}
          />
          {showPasswordError && (
            <span className="field-hint field-hint--error">
              {errors.password}
            </span>
          )}
        </label>

        <label className="field">
          <span className="field-label">Повторите пароль</span>
          <input
            className="input"
            type="password"
            value={passwordConfirm}
            onChange={(event) => setPasswordConfirm(event.target.value)}
            autoComplete="new-password"
            minLength={6}
            maxLength={72}
          />
          {showConfirmError && (
            <span className="field-hint field-hint--error">
              {errors.passwordConfirm}
            </span>
          )}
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

// Определяет, к какому полю относится ошибка FastAPI.
function parseServerError(err) {
  const detail = err.response?.data?.detail

  if (typeof detail === 'string') {
    // «Пользователь с таким email уже существует» и подобные.
    const field = detail.toLowerCase().includes('email') ? 'email' : ''
    return { field, text: detail }
  }

  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0]
    const loc = Array.isArray(first?.loc) ? first.loc : []
    const raw = typeof first?.msg === 'string' ? first.msg : ''
    const text = raw.replace(/^Value error,\s*/, '')

    if (loc.includes('email')) return { field: 'email', text }
    if (loc.includes('password_confirm')) {
      return { field: 'passwordConfirm', text: text || 'Пароли не совпадают' }
    }
    if (loc.includes('password')) return { field: 'password', text }
    return { field: '', text }
  }

  return { field: '', text: 'Не удалось зарегистрироваться.' }
}
