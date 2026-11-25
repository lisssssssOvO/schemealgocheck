import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useEdgesState, useNodesState } from '@xyflow/react'

import useEditorActions from './useEditorActions.js'
import useEditorClipboard from './useEditorClipboard.js'
import useEditorExport from './useEditorExport.js'
import useEditorHistory from './useEditorHistory.js'
import useEditorSave from './useEditorSave.js'

/**
 * Вся логика редактора схемы.
 *
 * Хук держит состояние холста и собирает результат пяти тематических
 * подхуков. Порядок вызова задан зависимостями между ними:
 *
 * 1. история — создаёт `snapshot` и `commitHistory`;
 * 2. буфер — пользуется `snapshot`/`commitHistory`;
 * 3. действия — создаёт обработчики правки и заполняет ref-объекты;
 * 4. сохранение — читает эти ref при загрузке схемы;
 * 5. экспорт — пользуется обработчиками и сеттерами сообщений.
 *
 * Порядок важен и для эффектов: React выполняет их в порядке
 * объявления, поэтому загрузка в подхуке сохранения видит уже
 * заполненные `handleLabelChangeRef` и `interactionHandlersRef`.
 *
 * Страница остаётся тонкой: она только раскладывает разметку и
 * передаёт значения в Toolbar, ValidationPanel и ReactFlow.
 *
 * Поведение и порядок вызовов сохранены прежними — это перенос
 * кода, а не переработка алгоритмов.
 */
export default function useEditor() {
  const navigate = useNavigate()
  const { id } = useParams()

  const [nodes, setNodes, onNodesChange] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])

  const [name, setName] = useState('Новая схема')

  // Выделенный блок — для панели форматирования текста.
  const selectedNode = nodes.find((node) => node.selected) ?? null

  // Ссылки на обработчики и сеттеры нужны подхукам, которые вызываются
  // раньше объявления самих обработчиков. Заполняются эффектами.
  const handleLabelChangeRef = useRef(null)
  const handleEdgeLabelChangeRef = useRef(null)
  const interactionHandlersRef = useRef({})
  const statusRef = useRef({ setMessage: null, setCheckResult: null })

  // Прокси для сброса результата проверки: настоящий сеттер объявлен
  // в useEditorSave. К моменту любого действия пользователя он уже
  // опубликован в statusRef.
  const clearCheckResult = useCallback(() => {
    statusRef.current.setCheckResult?.(null)
  }, [])

  // 1. История: снимки, undo/redo, жесты.
  const history = useEditorHistory({
    nodes,
    edges,
    setNodes,
    setEdges,
    handleLabelChangeRef,
    handleEdgeLabelChangeRef,
    interactionHandlersRef,
  })

  // 2. Буфер обмена: копирование и вставка.
  const clipboard = useEditorClipboard({
    nodes,
    edges,
    setNodes,
    setEdges,
    snapshot: history.snapshot,
    commitHistory: history.commitHistory,
    setCheckResult: clearCheckResult,
    handleLabelChangeRef,
    handleEdgeLabelChangeRef,
  })

  // 3. Действия с данными: правки, соединения, выделение.
  // Объявлены до сохранения: их эффект заполняет ref-объекты, которые
  // загрузка схемы читает при открытии.
  const actions = useEditorActions({
    nodes,
    edges,
    setNodes,
    setEdges,
    selectedNode,
    commitHistory: history.commitHistory,
    beginInteraction: history.beginInteraction,
    endInteraction: history.endInteraction,
    handleLabelChangeRef,
    handleEdgeLabelChangeRef,
    interactionHandlersRef,
    statusRef,
  })

  // 4. Сохранение, загрузка и проверка схемы.
  const save = useEditorSave({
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
  })

  // 5. Экспорт и импорт файлов.
  const exporter = useEditorExport({
    nodes,
    edges,
    setNodes,
    setEdges,
    setMessage: save.setMessage,
    setCheckResult: save.setCheckResult,
    handleLabelChange: actions.handleLabelChange,
    handleEdgeLabelChange: actions.handleEdgeLabelChange,
    interactionHandlers: actions.interactionHandlers,
  })

  // Горячие клавиши. Пропускаем события, когда пользователь печатает
  // в поле ввода: там Ctrl+C/V/Z должны работать по-своему.
  const { undo, redo } = history
  const { copySelection, pasteSelection } = clipboard

  useEffect(() => {
    function onKeyDown(event) {
      const target = event.target
      const tag = target?.tagName
      const isTyping =
        tag === 'INPUT' || tag === 'TEXTAREA' || target?.isContentEditable

      const ctrl = event.ctrlKey || event.metaKey
      if (!ctrl) return

      const key = event.key.toLowerCase()

      if (isTyping) return

      if (key === 'z' && !event.shiftKey) {
        event.preventDefault()
        undo()
      } else if ((key === 'z' && event.shiftKey) || key === 'y') {
        event.preventDefault()
        redo()
      } else if (key === 'c') {
        event.preventDefault()
        copySelection()
      } else if (key === 'v') {
        event.preventDefault()
        pasteSelection()
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [undo, redo, copySelection, pasteSelection])

  return {
    // Холст.
    nodes,
    edges,
    onNodesChange,
    onEdgesChange,
    onConnect: actions.onConnect,
    isValidConnection: actions.isValidConnection,
    onInit: actions.onInit,

    // Действия.
    addNode: actions.addNode,
    undo: history.undo,
    redo: history.redo,
    canUndo: history.canUndo,
    canRedo: history.canRedo,
    commitHistory: history.commitHistory,
    beginInteraction: history.beginInteraction,
    endInteraction: history.endInteraction,

    // Шапка и левая панель.
    name,
    setName,
    message: save.message,
    saving: save.saving,
    checking: save.checking,
    exporting: exporter.exporting,
    goBack: save.goBack,

    // Загрузка.
    loading: save.loading,
    loadError: save.loadError,

    // Правая панель.
    selectedNode,
    setNodeTextStyle: actions.setNodeTextStyle,
    focusNode: actions.focusElement,
    valid: save.valid,
    errors: save.errors,

    // Операции.
    handleSave: save.handleSave,
    handleValidate: save.handleValidate,
    handleExportSvg: exporter.handleExportSvg,
    handleExportPng: exporter.handleExportPng,
    handleDownloadJson: exporter.handleDownloadJson,
    handleLoad: exporter.handleLoad,
    handleUploadJson: exporter.handleUploadJson,
  }
}
