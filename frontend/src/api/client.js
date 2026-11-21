import axios from 'axios'

export const TOKEN_KEY = 'token'

/**
 * Читает payload JWT без проверки подписи.
 *
 * Подпись проверяет только сервер: на фронтенде секрета нет.
 * Здесь нужно лишь узнать срок действия (exp), чтобы не показывать
 * страницу с заведомо просроченным токеном.
 */
function decodeJwtPayload(token) {
  try {
    const segment = token.split('.')[1]
    if (!segment) return null

    // base64url -> base64, затем декодирование UTF-8.
    const base64 = segment.replace(/-/g, '+').replace(/_/g, '/')
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=')
    const json = decodeURIComponent(
      atob(padded)
        .split('')
        .map((char) => '%' + char.charCodeAt(0).toString(16).padStart(2, '0'))
        .join(''),
    )
    return JSON.parse(json)
  } catch {
    // Битый токен — считаем, что данных нет.
    return null
  }
}

/** Срок действия токена истёк (или токен нечитаем). */
export function isTokenExpired(token) {
  if (!token) return true

  const payload = decodeJwtPayload(token)
  if (!payload || typeof payload.exp !== 'number') {
    // Без exp проверить срок нельзя, но и доверять такому токену не стоит.
    return true
  }

  // exp указан в секундах, Date.now() — в миллисекундах.
  return payload.exp * 1000 <= Date.now()
}

/** Возвращает действующий токен или null, попутно удаляя просроченный. */
export function getValidToken() {
  const token = localStorage.getItem(TOKEN_KEY)
  if (!token) return null

  if (isTokenExpired(token)) {
    localStorage.removeItem(TOKEN_KEY)
    return null
  }

  return token
}

// Базовый URL относительный: в разработке запросы уходят на /api,
// откуда их забирает прокси Vite и передаёт на бэкенд.
const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
})

// Подставляем токен в каждый запрос, если он сохранён.
api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Если сервер ответил 401, токен больше недействителен:
// удаляем его и отправляем на страницу входа.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status
    const url = error.config?.url ?? ''

    // Ошибку входа и регистрации обрабатывает сама форма: там 401
    // означает «неверный пароль», а не просроченный токен.
    // Без этой проверки неудачный вход перезагружал бы страницу
    // и стирал сообщение об ошибке.
    const isAuthRequest = url.includes('/auth/login') || url.includes('/auth/register')

    if (status === 401 && !isAuthRequest) {
      localStorage.removeItem(TOKEN_KEY)
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }

    return Promise.reject(error)
  },
)

export default api
