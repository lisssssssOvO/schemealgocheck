import { useNavigate } from 'react-router-dom'
import {
  Background,
  BackgroundVariant,
  Controls,
  ReactFlow,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'

import Toolbar from '../components/Toolbar.jsx'
import ValidationPanel from '../components/ValidationPanel.jsx'
import { nodeTypes } from '../components/Nodes/index.js'
import { edgeTypes } from '../components/Edges/index.js'
import useEditor from '../hooks/useEditor.js'
import { EDGE_OPTIONS } from '../lib/graph.js'

/**
 * Страница редактора схем.
 *
 * Вся логика живёт в useEditor, разметка панелей — в Toolbar
 * и ValidationPanel. Здесь остаются только раскладка и настройки
 * холста React Flow.
 */
export default function EditorPage() {
  const navigate = useNavigate()
  const editor = useEditor()

  if (editor.loading) {
    return (
      <div className="page">
        <p className="muted">Загрузка схемы…</p>
      </div>
    )
  }

  if (editor.loadError) {
    return (
      <div className="page">
        <div className="alert alert-error">{editor.loadError}</div>
        <button
          className="button button-secondary"
          type="button"
          onClick={() => navigate('/dashboard')}
        >
          ← Вернуться к списку
        </button>
      </div>
    )
  }

  return (
    <div className="editor-page">
      <Toolbar
        onAddNode={editor.addNode}
        onSave={editor.handleSave}
        onLoad={editor.handleLoad}
        onExportPng={editor.handleExportPng}
        onExportSvg={editor.handleExportSvg}
        onValidate={editor.handleValidate}
        onDownloadJson={editor.handleDownloadJson}
        onUploadJson={editor.handleUploadJson}
        onBack={editor.goBack}
        onUndo={editor.undo}
        onRedo={editor.redo}
        canUndo={editor.canUndo}
        canRedo={editor.canRedo}
        name={editor.name}
        onNameChange={editor.setName}
        message={editor.message}
        saving={editor.saving}
        checking={editor.checking}
        exporting={editor.exporting}
      >
        <div className="editor-canvas">
          <ReactFlow
            nodes={editor.nodes}
            edges={editor.edges}
            onInit={editor.onInit}
            onNodesChange={editor.onNodesChange}
            // Перетаскивание — один шаг истории, а не пиксель за пикселем.
            onNodeDragStart={editor.beginInteraction}
            onNodeDragStop={editor.endInteraction}
            onSelectionDragStart={editor.beginInteraction}
            onSelectionDragStop={editor.endInteraction}
            // Удаление узлов и связей — отдельный шаг истории.
            onNodesDelete={() => setTimeout(() => editor.commitHistory(), 0)}
            onEdgesDelete={() => setTimeout(() => editor.commitHistory(), 0)}
            onEdgesChange={editor.onEdgesChange}
            onConnect={editor.onConnect}
            isValidConnection={editor.isValidConnection}
            nodeTypes={nodeTypes}
            edgeTypes={edgeTypes}
            defaultEdgeOptions={EDGE_OPTIONS}
            // Панорамирование — средней и правой кнопкой мыши,
            // а левая отдана рамке выделения (иначе selectionOnDrag
            // не работает: конфликтует с перетаскиванием холста).
            panOnDrag={[1, 2]}
            selectionOnDrag
            // Shift/Ctrl добавляют элементы к уже выделенным.
            selectionKeyCode="Shift"
            multiSelectionKeyCode={['Shift', 'Control', 'Meta']}
            selectionMode="partial"
            zoomOnScroll
            // Привязка к сетке: блоки «прилипают» к узлам с шагом 20 px.
            snapToGrid
            snapGrid={[20, 20]}
            // Удаление выделенного по Delete или Backspace.
            deleteKeyCode={['Delete', 'Backspace']}
            proOptions={{ hideAttribution: true }}
          >
            <Background
              id="grid-dots"
              variant={BackgroundVariant.Dots}
              gap={20}
              // React Flow берёт этот size как диаметр, а радиус
              // получается вдвое меньше — отсюда мелкие точки.
              size={3}
              color="#94a3b8"
            />
            <Controls />
          </ReactFlow>
        </div>

        <ValidationPanel
          errors={editor.errors}
          valid={editor.valid}
          onNodeClick={editor.focusNode}
          selectedNode={editor.selectedNode}
          onTextStyleChange={editor.setNodeTextStyle}
        />
      </Toolbar>
    </div>
  )
}
