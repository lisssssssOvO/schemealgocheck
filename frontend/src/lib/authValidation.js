// Правила email и пароля.

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/

export const EMAIL_HINT = 'student@vyatsu.ru'

export const EMAIL_ERROR = 'Введите корректный email (например, student@vyatsu.ru)'

// Проверяет, что введённое похоже на адрес почты.
export function isValidEmail(value) {
  return EMAIL_RE.test(String(value ?? '').trim())
}

export function normalizeEmail(value) {
  return String(value ?? '').trim().toLowerCase()
}
