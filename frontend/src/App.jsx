import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { getValidToken } from './api/client.js'
import DashboardPage from './pages/DashboardPage.jsx'
import EditorPage from './pages/EditorPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'

/**
 * Пропускает дальше только авторизованного пользователя.
 *
 * Токен проверяется дважды: что он есть и что срок действия (exp)
 * ещё не истёк. Просроченный токен удаляется здесь же, чтобы
 * интерсептор и запросы к API не получали его снова.
 */
function ProtectedRoute({ children }) {
  const token = getValidToken()

  if (!token) {
    // replace: чтобы кнопка «назад» не возвращала на закрытую страницу.
    return <Navigate to="/login" replace />
  }

  return children
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />

        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/editor/:id?"
          element={
            <ProtectedRoute>
              <EditorPage />
            </ProtectedRoute>
          }
        />

        {/* Корень и любые неизвестные адреса ведут в личный кабинет. */}
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
