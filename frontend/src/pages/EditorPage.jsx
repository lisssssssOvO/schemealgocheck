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

// страница редактора: холст и панели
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
            onNodeDragStart={editor.beginInteraction}
            onNodeDragStop={editor.endInteraction}
            onSelectionDragStart={editor.beginInteraction}
            onSelectionDragStop={editor.endInteraction}
            onNodesDelete={editor.handleNodesDelete}
            onEdgesDelete={() => setTimeout(() => editor.commitHistory(), 0)}
            onEdgesChange={editor.onEdgesChange}
            onConnect={editor.onConnect}
            onReconnect={editor.onReconnect}
            onReconnectStart={editor.onReconnectStart}
            onReconnectEnd={editor.onReconnectEnd}
            edgesReconnectable
            reconnectRadius={14}
            isValidConnection={editor.isValidConnection}
            nodeTypes={nodeTypes}
            edgeTypes={edgeTypes}
            defaultEdgeOptions={EDGE_OPTIONS}
            panOnDrag={[1, 2]}
            selectionOnDrag
            selectionKeyCode="Shift"
            multiSelectionKeyCode={['Shift', 'Control', 'Meta']}
            selectionMode="partial"
            zoomOnScroll
            snapToGrid
            snapGrid={[20, 20]}
            deleteKeyCode={['Delete', 'Backspace']}
            proOptions={{ hideAttribution: true }}
          >
            <Background
              id="grid-dots"
              variant={BackgroundVariant.Dots}
              gap={20}
              size={3}
              color="#cbd5e1"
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
          selectedComment={editor.selectedComment}
          onAddComment={editor.addComment}
          onCommentChange={editor.updateComment}
        />
      </Toolbar>
    </div>
  )
}
