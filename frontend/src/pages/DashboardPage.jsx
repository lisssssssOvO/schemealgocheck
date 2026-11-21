import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import api, { TOKEN_KEY } from '../api/client.js'

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function DashboardPage() {
  const navigate = useNavigate()

  const [schemas, setSchemas] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [deletingId, setDeletingId] = useState(null)

  const loadSchemas = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const response = await api.get('/schemas')
      setSchemas(response.data)
    } catch (err) {
      setError(
        err.response?.data?.detail ?? 'Не удалось загрузить список схем.',
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadSchemas()
  }, [loadSchemas])

  function handleLogout() {
    localStorage.removeItem(TOKEN_KEY)
    navigate('/login', { replace: true })
  }

  async function handleDelete(schema) {
    // Удаление необратимо, поэтому спрашиваем подтверждение.
    const confirmed = window.confirm(
      `Удалить схему «${schema.name}»? Это действие нельзя отменить.`,
    )
    if (!confirmed) return

    setDeletingId(schema.id)
    setError('')

    try {
      await api.delete(`/schemas/${schema.id}`)
      // Убираем схему из списка локально, не перезапрашивая весь список.
      setSchemas((current) => current.filter((item) => item.id !== schema.id))
    } catch (err) {
      if (err.response?.status !== 404) {
        setError(err.response?.data?.detail ?? 'Не удалось удалить схему.')
      }
      // 404 означает, что схема уже удалена — обновляем список.
      setSchemas((current) => current.filter((item) => item.id !== schema.id))
    } finally {
      setDeletingId(null)
    }
  }

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1 className="page-title">Мои схемы</h1>
          <p className="muted page-subtitle">
            Схемы алгоритмов по ГОСТ 19.701-90
          </p>
        </div>

        <div className="page-actions">
          <Link className="button button-primary button-auto" to="/editor">
            Создать схему
          </Link>
          <button
            className="button button-secondary"
            type="button"
            onClick={handleLogout}
          >
            Выйти
          </button>
        </div>
      </header>

      <main className="page-body">
        {error && <div className="alert alert-error">{error}</div>}

        {loading ? (
          <p className="muted">Загрузка схем…</p>
        ) : schemas.length === 0 ? (
          <div className="card empty-state">
            <h2 className="empty-title">Пока нет ни одной схемы</h2>
            <p className="muted">
              Создайте первую схему алгоритма — она появится в этом списке.
            </p>
            <Link className="button button-primary button-auto" to="/editor">
              Создать схему
            </Link>
          </div>
        ) : (
          <ul className="schema-list">
            {schemas.map((schema) => (
              <li className="card schema-item" key={schema.id}>
                <div className="schema-info">
                  <h2 className="schema-name">{schema.name}</h2>
                  <p className="schema-meta muted">
                    Изменена: {formatDate(schema.updated_at)}
                  </p>
                </div>

                <div className="schema-actions">
                  <Link
                    className="button button-secondary"
                    to={`/editor/${schema.id}`}
                  >
                    Редактировать
                  </Link>
                  <button
                    className="button button-danger"
                    type="button"
                    disabled={deletingId === schema.id}
                    onClick={() => handleDelete(schema)}
                  >
                    {deletingId === schema.id ? 'Удаление…' : 'Удалить'}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </main>
    </div>
  )
}
