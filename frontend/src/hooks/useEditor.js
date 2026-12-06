import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useEdgesState, useNodesState } from '@xyflow/react'

import useEditorActions from './useEditorActions.js'
import useEditorClipboard from './useEditorClipboard.js'
import useEditorExport from './useEditorExport.js'
import useEditorHistory from './useEditorHistory.js'
import useEditorSave from './useEditorSave.js'
import { applyChangesWithComments, findCommentFor, removeCommentsOf } from '../lib/comments.js'

// собирает все подхуки редактора в один
export default function useEditor() {
  const navigate = useNavigate()
  const { id } = useParams()

  const [nodes, setNodes] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])

  // Изменения холста проходят через привязку комментариев: они едут за
  // родителем и удаляются вместе с ним.
  const onNodesChange = useCallback(
    (changes) => {
      setNodes((current) => applyChangesWithComments(current, changes))
    },
    [setNodes],
  )

  const [name, setName] = useState('Новая схема')

  const selectedNode = nodes.find((node) => node.selected) ?? null

  const handleLabelChangeRef = useRef(null)
  const handleEdgeLabelChangeRef = useRef(null)
  const interactionHandlersRef = useRef({})
  const statusRef = useRef({ setMessage: null, setCheckResult: null })

  // сбрасывает старый результат проверки
  const clearCheckResult = useCallback(() => {
    statusRef.current.setCheckResult?.(null)
  }, [])

  const history = useEditorHistory({
    nodes,
    edges,
    setNodes,
    setEdges,
    handleLabelChangeRef,
    handleEdgeLabelChangeRef,
    interactionHandlersRef,
  })

  // Удаление через React Flow: вместе с блоком убираем его комментарий.
  const handleNodesDelete = useCallback(
    (deleted) => {
      const ids = (deleted ?? []).map((node) => node.id)
      if (ids.length > 0) {
        setNodes((current) => removeCommentsOf(current, ids))
      }
      setTimeout(() => history.commitHistory(), 0)
    },
    [setNodes, history.commitHistory],
  )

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

  const { undo, redo } = history
  const { copySelection, pasteSelection } = clipboard

  // Обработчики держим в ref: клавиатурный слушатель подписывается один раз
  // и всегда вызывает самую свежую версию. Раньше эффект пересоздавался при
  // каждом изменении nodes/edges, и нажатие «проскакивало» между
  // переподписками — отсюда нестабильное копирование.
  const keyHandlersRef = useRef({ undo, redo, copy: copySelection, paste: pasteSelection })

  useEffect(() => {
    keyHandlersRef.current = { undo, redo, copy: copySelection, paste: pasteSelection }
  }, [undo, redo, copySelection, pasteSelection])

  useEffect(() => {
    // обрабатывает Ctrl+Z/Y/C/V на уровне окна
    function onKeyDown(event) {
      const ctrl = event.ctrlKey || event.metaKey
      if (!ctrl) return

      const target = event.target
      const tag = target?.tagName
      const isTyping =
        tag === 'INPUT' || tag === 'TEXTAREA' || target?.isContentEditable
      if (isTyping) return

      // event.key зависит от раскладки, поэтому дополнительно смотрим код.
      const key = (event.key || '').toLowerCase()
      const code = event.code || ''
      const handlers = keyHandlersRef.current

      const pressedZ = key === 'z' || code === 'KeyZ'
      const pressedY = key === 'y' || code === 'KeyY'
      const pressedC = key === 'c' || code === 'KeyC'
      const pressedV = key === 'v' || code === 'KeyV'

      if (pressedZ && event.shiftKey) {
        event.preventDefault()
        handlers.redo()
      } else if (pressedZ) {
        event.preventDefault()
        handlers.undo()
      } else if (pressedY) {
        event.preventDefault()
        handlers.redo()
      } else if (pressedC) {
        event.preventDefault()
        handlers.copy()
      } else if (pressedV) {
        event.preventDefault()
        handlers.paste()
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  return {
    nodes,
    edges,
    onNodesChange,
    onEdgesChange,
    handleNodesDelete: handleNodesDelete,
    onConnect: actions.onConnect,
    onReconnect: actions.onReconnect,
    onReconnectStart: actions.onReconnectStart,
    onReconnectEnd: actions.onReconnectEnd,
    isValidConnection: actions.isValidConnection,
    onInit: actions.onInit,

    addNode: actions.addNode,
    undo: history.undo,
    redo: history.redo,
    canUndo: history.canUndo,
    canRedo: history.canRedo,
    commitHistory: history.commitHistory,
    beginInteraction: history.beginInteraction,
    endInteraction: history.endInteraction,

    name,
    setName,
    message: save.message,
    saving: save.saving,
    checking: save.checking,
    exporting: exporter.exporting,
    goBack: save.goBack,
    isDirty: save.isDirty,

    loading: save.loading,
    loadError: save.loadError,

    selectedNode,
    setNodeTextStyle: actions.setNodeTextStyle,
    focusNode: actions.focusElement,
    valid: save.valid,
    errors: save.errors,

    // Комментарий — свойство выделенного блока.
    selectedComment: selectedNode
      ? findCommentFor(nodes, selectedNode.id)
      : null,
    addComment: actions.addComment,
    updateComment: actions.updateComment,

    handleSave: save.handleSave,
    handleValidate: save.handleValidate,
    handleExportSvg: exporter.handleExportSvg,
    handleExportPng: exporter.handleExportPng,
    handleDownloadJson: exporter.handleDownloadJson,
    handleLoad: exporter.handleLoad,
    handleUploadJson: exporter.handleUploadJson,
  }
}
