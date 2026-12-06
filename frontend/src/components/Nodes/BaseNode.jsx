import { useEffect, useRef, useState } from 'react'
import { Handle, NodeResizeControl, Position } from '@xyflow/react'

import ShapeSvg from './NodeShape.jsx'

const RESIZE_CORNERS = ['top-left', 'top-right', 'bottom-left', 'bottom-right']

const RESIZE_SIDES = ['top', 'right', 'bottom', 'left']

// общий узел ГОСТ: текст, ресайз, точки входа
export default function BaseNode({
  id,
  data,
  selected,
  shapeType,
  modifier,
  sideOutputs = false,
  labelPlaceholder = '',
  loopFields = false,
  noHandles = false,
  resizable = true,
  shapeMirrored = false,
}) {
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(data.label ?? '')
  const inputRef = useRef(null)

  useEffect(() => {
    setValue(data.label ?? '')
  }, [data.label])

  useEffect(() => {
    if (editing) {
      inputRef.current?.focus()
      inputRef.current?.select()
    }
  }, [editing])

  // сохраняет отредактированную подпись
  function commit() {
    setEditing(false)
    const trimmed = value.trim()

    // Пустой текст допустим у любого блока: подпись — необязательный реквизит.
    // Валидатор сам сообщит, если блок без подписи непонятен.
    if (trimmed !== (data.label ?? '')) {
      data.onLabelChange?.(id, trimmed)
    }
  }

  // Enter сохраняет текст, Escape отменяет
  function handleKeyDown(event) {
    if (event.key === 'Enter') {
      event.preventDefault()
      commit()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      setValue(data.label ?? '')
      setEditing(false)
    }
  }

  const textStyle = {
    ...(data.fontSize ? { fontSize: `${data.fontSize}px` } : null),
    ...(data.textAlign ? { textAlign: data.textAlign, width: '100%' } : null),
  }

  const resizeHandlers = {
    minWidth: 80,
    minHeight: 40,
    onResizeStart: () => data.onInteractionStart?.(),
    onResizeEnd: () => data.onInteractionEnd?.(),
  }

  // пишет поле узла в data
  function patchData(patch) {
    data.onDataChange?.(id, patch)
  }

  return (
    <>
      {selected && resizable && (
        <>
          {RESIZE_CORNERS.map((position) => (
            <NodeResizeControl
              key={position}
              position={position}
              className="gost-resize-corner"
              {...resizeHandlers}
            >
              <span className="gost-resize-grip" />
            </NodeResizeControl>
          ))}

          {RESIZE_SIDES.map((position) => (
            <NodeResizeControl
              key={position}
              position={position}
              variant="line"
              className="gost-resize-line"
              {...resizeHandlers}
            />
          ))}
        </>
      )}

      <div
        className={`gost-node gost-node--${modifier}${selected ? ' is-selected' : ''}${loopFields ? ' gost-node--with-fields' : ''}`}
        onDoubleClick={loopFields ? undefined : () => setEditing(true)}
        title={loopFields ? undefined : 'Двойной клик — изменить текст'}
      >
        <ShapeSvg nodeType={shapeType} mirrored={shapeMirrored} />

        {!noHandles && (
          <Handle type="target" position={Position.Top} id="in" />
        )}

        {sideOutputs && (
          <>
            <Handle
              type="source"
              position={Position.Left}
              id="out-left"
              className="gost-handle gost-handle--side"
            />
            <Handle
              type="source"
              position={Position.Right}
              id="out-right"
              className="gost-handle gost-handle--side"
            />
          </>
        )}

        {editing ? (
          <input
            ref={inputRef}
            className="gost-node-input nodrag"
            style={textStyle}
            value={value}
            placeholder={labelPlaceholder || undefined}
            onChange={(event) => setValue(event.target.value)}
            onBlur={commit}
            onKeyDown={handleKeyDown}
          />
        ) : data.label ? (
          <span className="gost-node-text" style={textStyle}>
            {data.label}
          </span>
        ) : (
          <span className="gost-node-text gost-node-text--placeholder" style={textStyle}>
            {labelPlaceholder}
          </span>
        )}

        {loopFields && (
          <div className="gost-node-fields nodrag" onDoubleClick={(e) => e.stopPropagation()}>
            <label className="gost-node-field">
              <span className="gost-node-field-label">Имя цикла</span>
              <input
                className="gost-node-field-input"
                value={data.loopName ?? ''}
                placeholder="например, loop1"
                onChange={(event) => patchData({ loopName: event.target.value })}
                aria-label="Имя цикла"
              />
            </label>

            <label className="gost-node-field">
              <span className="gost-node-field-label">Условие</span>
              <input
                className="gost-node-field-input"
                value={data.condition ?? ''}
                placeholder="например, i < 10"
                onChange={(event) => patchData({ condition: event.target.value })}
                aria-label="Условие цикла"
              />
            </label>
          </div>
        )}

        {!noHandles && (
          <Handle
            type="source"
            position={Position.Bottom}
            id="out"
            className="gost-handle"
          />
        )}
      </div>
    </>
  )
}
