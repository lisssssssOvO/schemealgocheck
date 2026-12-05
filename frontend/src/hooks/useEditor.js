import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useEdgesState, useNodesState } from '@xyflow/react'

import useEditorActions from './useEditorActions.js'
import useEditorClipboard from './useEditorClipboard.js'
import useEditorExport from './useEditorExport.js'
import useEditorHistory from './useEditorHistory.js'
import useEditorSave from './useEditorSave.js'

// собирает все подхуки редактора в один
export default function useEditor() {
  const navigate = useNavigate()
  const { id } = useParams()

  const [nodes, setNodes, onNodesChange] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])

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

  useEffect(() => {
    // обрабатывает Ctrl+Z/Y/C/V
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
    nodes,
    edges,
    onNodesChange,
    onEdgesChange,
    onConnect: actions.onConnect,
    onReconnect: actions.onReconnect,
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

    handleSave: save.handleSave,
    handleValidate: save.handleValidate,
    handleExportSvg: exporter.handleExportSvg,
    handleExportPng: exporter.handleExportPng,
    handleDownloadJson: exporter.handleDownloadJson,
    handleLoad: exporter.handleLoad,
    handleUploadJson: exporter.handleUploadJson,
  }
}
