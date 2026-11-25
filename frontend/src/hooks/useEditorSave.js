import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import api from '../api/client.js'
import {
  normalizeEdges,
  normalizeNodes,
  stripHandlers,
} from '../lib/graph.js'

// загрузка, сохранение и проверка схемы
export default function useEditorSave({
  id,
  name,
  setName,
  nodes,
  edges,
  setNodes,
  setEdges,
  handleLabelChangeRef,
  handleEdgeLabelChangeRef,
  interactionHandlersRef,
  statusRef,
}) {
  const navigate = useNavigate()

  const [loading, setLoading] = useState(Boolean(id))
  const [loadError, setLoadError] = useState('')
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState(null)

  const [checking, setChecking] = useState(false)
  const [checkResult, setCheckResult] = useState(null)

  // Сохраняем функции в statusRef, чтобы другие хуки могли их вызвать.
  useEffect(() => {
    statusRef.current.setMessage = setMessage
    statusRef.current.setCheckResult = setCheckResult
  }, [statusRef])

  useEffect(() => {
    if (!id) {
      setLoading(false)
      return
    }

    let cancelled = false
    setLoading(true)
    setLoadError('')

    api
      .get(`/schemas/${id}`)
      .then((response) => {
        if (cancelled) return
        const schema = response.data
        const data = schema.data ?? {}

        setName(schema.name ?? 'Без названия')

        // Берем обработчики из ref, потому что они создаются позже в useEditorActions.
        setNodes(
          normalizeNodes(
            data.nodes ?? [],
            handleLabelChangeRef.current,
            interactionHandlersRef.current,
          ),
        )
        setEdges(
          normalizeEdges(data.edges ?? [], handleEdgeLabelChangeRef.current),
        )
      })
      .catch((err) => {
        if (cancelled) return
        setLoadError(
          err.response?.status === 404
            ? 'Схема не найдена или недоступна.'
            : err.response?.data?.detail ?? 'Не удалось загрузить схему.',
        )
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [
    id,
    handleLabelChangeRef,
    handleEdgeLabelChangeRef,
    interactionHandlersRef,
    setName,
    setNodes,
    setEdges,
  ])

  // сохраняет схему в БД
  const handleSave = useCallback(async () => {
    setSaving(true)
    setMessage(null)

    const clean = stripHandlers(nodes, edges)
    const payload = {
      name: name.trim() || 'Без названия',
      data: clean,
    }

    try {
      if (id) {
        await api.put(`/schemas/${id}`, payload)
        setMessage({ type: 'success', text: 'Схема сохранена.' })
      } else {
        const response = await api.post('/schemas', payload)
        setMessage({ type: 'success', text: 'Схема создана.' })
        navigate(`/editor/${response.data.id}`, { replace: true })
      }
    } catch (err) {
      const detail = err.response?.data?.detail
      setMessage({
        type: 'error',
        text:
          typeof detail === 'string' ? detail : 'Не удалось сохранить схему.',
      })
    } finally {
      setSaving(false)
    }
  }, [nodes, edges, name, id, navigate])

  // проверяет схему по ГОСТу
  const handleValidate = useCallback(async () => {
    setChecking(true)
    setCheckResult(null)
    setMessage(null)

    try {
      const clean = stripHandlers(nodes, edges)
      const response = await api.post('/schemas/validate', clean)
      setCheckResult(response.data)
    } catch (err) {
      const detail = err.response?.data?.detail
      setMessage({
        type: 'error',
        text:
          typeof detail === 'string'
            ? detail
            : 'Не удалось проверить схему.',
      })
    } finally {
      setChecking(false)
    }
  }, [nodes, edges])

  // возвращает к списку схем
  const goBack = useCallback(() => navigate('/dashboard'), [navigate])

  return {
    loading,
    loadError,
    saving,
    message,
    setMessage,
    checking,
    checkResult,
    setCheckResult,
    handleSave,
    handleValidate,
    goBack,
    valid: checkResult ? checkResult.valid : null,
    errors: checkResult?.errors ?? [],
  }
}
