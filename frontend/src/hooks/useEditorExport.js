import { useCallback, useState } from 'react'
import { getNodesBounds, getViewportForBounds } from '@xyflow/react'
import { toPng, toSvg } from 'html-to-image'

import {
  normalizeEdges,
  normalizeNodes,
  stripHandlers,
  validateImportedData,
} from '../lib/graph.js'
import { downloadDataUrl, downloadText } from '../lib/download.js'

/**
 * Экспорт схемы в SVG/PNG и обмен JSON-файлами.
 *
 * Хук владеет только состоянием `exporting` (какая кнопка показывает
 * «Скачивание…»). Сообщения о результате пишутся через `setMessage`
 * из useEditorSave, чтобы у всех операций был один канал обратной
 * связи для шапки редактора.
 */
export default function useEditorExport({
  nodes,
  edges,
  setNodes,
  setEdges,
  setMessage,
  setCheckResult,
  handleLabelChange,
  handleEdgeLabelChange,
  interactionHandlers,
}) {
  const [exporting, setExporting] = useState(null)

  // --- Экспорт в SVG и PNG ------------------------------------------
  const handleExport = useCallback(
    async (format) => {
      if (nodes.length === 0) {
        setMessage({ type: 'error', text: 'На холсте пока нет блоков.' })
        return
      }

      const viewport = document.querySelector('.react-flow__viewport')
      if (!viewport) {
        setMessage({ type: 'error', text: 'Холст ещё не готов.' })
        return
      }

      setExporting(format)
      setMessage(null)

      try {
        const bounds = getNodesBounds(nodes)
        const padding = 48
        const width = Math.max(Math.ceil(bounds.width + padding * 2), 240)
        const height = Math.max(Math.ceil(bounds.height + padding * 2), 240)

        // Подбираем масштаб так, чтобы все блоки поместились в кадр.
        const viewportTransform = getViewportForBounds(
          bounds,
          width,
          height,
          0.5,
          2,
        )

        const options = {
          backgroundColor: '#ffffff',
          width,
          height,
          style: {
            width: `${width}px`,
            height: `${height}px`,
            transform: `translate(${viewportTransform.x}px, ${viewportTransform.y}px) scale(${viewportTransform.zoom})`,
          },
          // Служебные элементы редактора не должны попадать в картинку.
          // Класс на body здесь не работает: html-to-image клонирует
          // поддерево холста, а не всю страницу, поэтому отбираем узлы
          // явно через filter.
          filter: (node) => {
            const cls = node?.classList
            if (!cls) return true
            return (
              !cls.contains('react-flow__handle') &&
              !cls.contains('react-flow__controls') &&
              !cls.contains('react-flow__panel') &&
              !cls.contains('react-flow__attribution') &&
              // Служебные элементы редактора: полосы захвата сегментов,
              // их подсветка и ручки. В картинке они не нужны.
              !cls.contains('edge-segment-hit') &&
              !cls.contains('edge-segment-highlight') &&
              !cls.contains('edge-segment-handle')
            )
          },
        }

        // Служебные элементы перетаскивания скрываются на время снимка.
        // html-to-image клонирует SVG целиком (cloneNode(true)) и не
        // применяет к его детям CSS, поэтому фильтр и классы не
        // работают. display: none на SVG-элементах в клоне не скрывает
        // фигуру, поэтому дополнительно обнуляем видимость.
        const serviceNodes = viewport.querySelectorAll(
          '.edge-segment-hit, .edge-segment-highlight, .edge-segment-handle',
        )
        const restoreStyles = []
        serviceNodes.forEach((node) => {
          restoreStyles.push([node, node.getAttribute('style')])
          node.style.display = 'none'
          node.style.visibility = 'hidden'
          node.style.opacity = '0'
        })

        try {
          if (format === 'svg') {
            const dataUrl = await toSvg(viewport, options)
            await downloadDataUrl(dataUrl, 'schema.svg')
          } else {
            const dataUrl = await toPng(viewport, { ...options, pixelRatio: 2 })
            await downloadDataUrl(dataUrl, 'schema.png')
          }
        } finally {
          restoreStyles.forEach(([node, previous]) => {
            if (previous === null) node.removeAttribute('style')
            else node.setAttribute('style', previous)
          })
        }

        setMessage({
          type: 'success',
          text:
            format === 'svg'
              ? 'Файл schema.svg скачан.'
              : 'Файл schema.png скачан.',
        })
      } catch (err) {
        setMessage({
          type: 'error',
          text: `Не удалось экспортировать: ${err?.message ?? 'неизвестная ошибка'}`,
        })
      } finally {
        setExporting(null)
      }
    },
    [nodes, setMessage],
  )

  const handleExportSvg = useCallback(() => handleExport('svg'), [handleExport])
  const handleExportPng = useCallback(() => handleExport('png'), [handleExport])

  // --- Работа с JSON-файлами ----------------------------------------
  const handleDownloadJson = useCallback(() => {
    const clean = stripHandlers(nodes, edges)
    const json = JSON.stringify(clean, null, 2)
    downloadText(json, 'schema.json', 'application/json')
    setMessage({ type: 'success', text: 'Файл schema.json скачан.' })
  }, [nodes, edges, setMessage])

  /**
   * Выбор файла открывает сам Toolbar: скрытый input живёт в шапке.
   * Хук только сбрасывает прошлый результат, чтобы сообщение
   * о предыдущей операции не путало пользователя.
   */
  const handleLoad = useCallback(() => {
    setMessage(null)
  }, [setMessage])

  /** Разбирает выбранный JSON-файл и заменяет содержимое холста. */
  const handleUploadJson = useCallback(
    async (file) => {
      if (!file) return

      setMessage(null)
      setCheckResult(null)

      let parsed
      try {
        const text = await file.text()
        parsed = JSON.parse(text)
      } catch {
        window.alert('Не удалось прочитать файл: это не корректный JSON.')
        return
      }

      const error = validateImportedData(parsed)
      if (error) {
        window.alert(`Файл не похож на схему. ${error}`)
        return
      }

      // Заменяем содержимое холста целиком.
      setNodes(
        normalizeNodes(parsed.nodes, handleLabelChange, interactionHandlers),
      )
      setEdges(normalizeEdges(parsed.edges, handleEdgeLabelChange))
      setMessage({
        type: 'success',
        text: `Загружено из файла: блоков ${parsed.nodes.length}, связей ${parsed.edges.length}.`,
      })
    },
    [
      handleLabelChange,
      handleEdgeLabelChange,
      interactionHandlers,
      setNodes,
      setEdges,
      setMessage,
      setCheckResult,
    ],
  )

  return {
    exporting,
    handleExport,
    handleExportSvg,
    handleExportPng,
    handleDownloadJson,
    handleLoad,
    handleUploadJson,
  }
}
