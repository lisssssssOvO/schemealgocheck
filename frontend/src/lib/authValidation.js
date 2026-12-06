// Общие правила проверки email и пароля на клиенте.
// Дублируют серверные, чтобы пользователь видел ошибку сразу, но
// окончательное решение всё равно за бэкендом.

// Почта: имя, «@», домен и точка с зоной не короче двух букв.
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/

export const EMAIL_HINT = 'student@vyatsu.ru'

export const EMAIL_ERROR = 'Введите корректный email (например, student@vyatsu.ru)'

// Проверяет, что строка похожа на email.
export function isValidEmail(value) {
  return EMAIL_RE.test(String(value ?? '').trim())
}

// Единый вид email: обрезаем пробелы и приводим к нижнему регистру.
export function normalizeEmail(value) {
  return String(value ?? '').trim().toLowerCase()
}

// Проверяет данные регистрации; возвращает текст ошибки или пустую строку.
export function validateRegistration({ email, password, passwordConfirm }) {
  if (!isValidEmail(email)) {
    return EMAIL_ERROR
  }
  if (String(password ?? '').length < 6) {
    return 'Пароль должен содержать не меньше 6 символов'
  }
  if (password !== passwordConfirm) {
    return 'Пароли не совпадают'
  }
  return ''
}
