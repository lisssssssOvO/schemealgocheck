import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import api from '../api/client.js'
import {
  canvasSnapshot,
  normalizeEdges,
  normalizeNodes,
  stripHandlers,
} from '../lib/graph.js'

// текст предупреждения о несохранённых изменениях
const UNSAVED_MESSAGE =
  'У вас есть несохраненные изменения. Вы уверены, что хотите уйти?'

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

  // Снимок холста на момент последнего сохранения (или загрузки).
  const savedSnapshotRef = useRef('')
  // Имя на момент последнего сохранения (или загрузки).
  const savedNameRef = useRef('')
  // Готов ли исходный снимок: до загрузки схемы сравнивать не с чем.
  const readyRef = useRef(false)
  const [isDirty, setIsDirty] = useState(false)

  // Сохраняем функции в statusRef, чтобы другие хуки могли их вызвать.
  useEffect(() => {
    statusRef.current.setMessage = setMessage
    statusRef.current.setCheckResult = setCheckResult
  }, [statusRef])

  useEffect(() => {
    if (!id) {
      // Новая схема: исходное состояние — пустой холст.
      savedSnapshotRef.current = canvasSnapshot([], [])
      savedNameRef.current = 'Новая схема'
      readyRef.current = true
      setIsDirty(false)
      setLoading(false)
      return
    }

    let cancelled = false
    setLoading(true)
    setLoadError('')
    readyRef.current = false

    api
      .get(`/schemas/${id}`)
      .then((response) => {
        if (cancelled) return
        const schema = response.data
        const data = schema.data ?? {}

        setName(schema.name ?? 'Без названия')

        // Берем обработчики из ref, потому что они создаются позже в useEditorActions.
        const loadedNodes = normalizeNodes(
          data.nodes ?? [],
          handleLabelChangeRef.current,
          interactionHandlersRef.current,
        )
        const loadedEdges = normalizeEdges(
          data.edges ?? [],
          handleEdgeLabelChangeRef.current,
        )

        setNodes(loadedNodes)
        setEdges(loadedEdges)

        // Загруженная схема — отправная точка, изменений ещё нет.
        savedSnapshotRef.current = canvasSnapshot(loadedNodes, loadedEdges)
        savedNameRef.current = (schema.name ?? 'Без названия').trim()
        readyRef.current = true
        setIsDirty(false)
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

  // Пересчитывает флаг изменений при каждом обновлении холста или имени.
  useEffect(() => {
    if (!readyRef.current) return
    const current = canvasSnapshot(nodes, edges)
    const nameChanged = name.trim() !== savedNameRef.current
    setIsDirty(current !== savedSnapshotRef.current || nameChanged)
  }, [nodes, edges, name])

  // Предупреждает о несохранённых изменениях при закрытии вкладки.
  useEffect(() => {
    if (!isDirty) return undefined

    function onBeforeUnload(event) {
      // Современные браузеры показывают своё окно, текст не используется,
      // но preventDefault и returnValue нужны, чтобы окно появилось.
      event.preventDefault()
      event.returnValue = UNSAVED_MESSAGE
      return UNSAVED_MESSAGE
    }

    window.addEventListener('beforeunload', onBeforeUnload)
    return () => window.removeEventListener('beforeunload', onBeforeUnload)
  }, [isDirty])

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
      // Сохранено — холст больше не считается изменённым.
      savedSnapshotRef.current = canvasSnapshot(nodes, edges)
      savedNameRef.current = name.trim() || 'Без названия'
      setIsDirty(false)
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

  // возвращает к списку схем, спрашивая про несохранённые изменения
  const goBack = useCallback(() => {
    if (isDirty && !window.confirm(UNSAVED_MESSAGE)) return
    navigate('/dashboard')
  }, [navigate, isDirty])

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
    isDirty,
    valid: checkResult ? checkResult.valid : null,
    errors: checkResult?.errors ?? [],
  }
}
