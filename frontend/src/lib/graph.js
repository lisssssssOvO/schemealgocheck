/**
 * Утилиты работы со схемой: создание узлов, нормализация данных
 * с сервера/из файла, подготовка к сохранению.
 *
 * Здесь нет React — только чистые функции над данными.
 */

import { MarkerType } from '@xyflow/react'

// --- Настройки рёбер -------------------------------------------------

/** Общие настройки рёбер: тип и обязательная стрелка на конце. */
export const EDGE_OPTIONS = {
  type: 'editable',
  markerEnd: { type: MarkerType.ArrowClosed, width: 18, height: 18 },
}

// --- Размеры ---------------------------------------------------------

/** Ширина блоков по умолчанию. */
export const DEFAULT_NODE_WIDTH = 150

/** Высота по умолчанию: у фигур она разная (см. NODE_SIZES). */
export const DEFAULT_NODE_HEIGHT = 60

/**
 * Размеры блоков по типу фигуры.
 *
 * React Flow ставит размер инлайн-стилем на обёртку узла, поэтому
 * CSS-правила `min-height` и `aspect-ratio` для конкретных фигур
 * не работали — инлайн перебивал их. Проще и надёжнее задавать
 * правильный размер сразу в данных узла:
 *
 * - ромб выше остальных, иначе текст не влезает в его узкую часть;
 * - терминатор чуть выше процесса, чтобы скругление читалось;
 * - соединитель квадратный 64x64: иначе окружность превращается
 *   в эллипс и линия входит в блок криво.
 */
export const NODE_SIZES = {
  decision: { width: 150, height: 96 },
  start: { width: 150, height: 64 },
  end: { width: 150, height: 64 },
  // Общий терминатор: та же форма «стадиона», что у start/end.
  terminator: { width: 150, height: 64 },
  connector: { width: 64, height: 64 },
  // Границы цикла несут два поля («Имя цикла» и «Условие»).
  // Блок чуть выше процесса, чтобы подписи полей читались,
  // но заметно компактнее прежних 190×120.
  loop_start: { width: 150, height: 84 },
  loop_end: { width: 150, height: 84 },
}

/** Размер блока указанного типа (ширина и высота). */
export function defaultNodeSize(type) {
  return NODE_SIZES[type] ?? {
    width: DEFAULT_NODE_WIDTH,
    height: DEFAULT_NODE_HEIGHT,
  }
}

/** Высота блока указанного типа. */
export function defaultNodeHeight(type) {
  return defaultNodeSize(type).height
}

/** Ширина блока указанного типа. */
export function defaultNodeWidth(type) {
  return defaultNodeSize(type).width
}

// --- Подписи по умолчанию --------------------------------------------

/**
 * По ГОСТ фигура сама по себе обозначает функцию, поэтому при
 * добавлении на холст блок остаётся пустым — текст вписывает
 * пользователь.
 *
 * Терминатор тоже добавляется пустым: роль блока («Начало» или
 * «Конец») пользователь задаёт сам, а валидатор определяет её по
 * надписи. Явные типы start и end сохранены для старых схем.
 */
export const DEFAULT_LABELS = {
  start: 'Начало',
  end: 'Конец',
  terminator: '',
}

// --- Создание узлов --------------------------------------------------

let nodeCounter = 0

/** Уникальный id узла в пределах сессии. */
export function nextNodeId(prefix = 'node') {
  nodeCounter += 1
  return `${prefix}_${Date.now()}_${nodeCounter}`
}

/** Создаёт узел указанного типа в заданной позиции. */
export function createNode(type, position, onLabelChange, interaction) {
  const size = defaultNodeSize(type)

  return {
    id: nextNodeId(),
    // type — ключ из карты nodeTypes: по нему React Flow выбирает
    // компонент отрисовки фигуры.
    type,
    position,
    // Размер зависит от фигуры: ромб выше, соединитель квадратный.
    width: size.width,
    height: size.height,
    data: {
      label: DEFAULT_LABELS[type] ?? '',
      nodeType: type,
      onLabelChange,
      ...(interaction ?? {}),
    },
  }
}

// --- Сериализация ----------------------------------------------------

/**
 * Убирает функции из data перед сохранением и отправкой на проверку.
 */
export function stripHandlers(nodes, edges) {
  return {
    nodes: nodes.map(({ data, ...rest }) => {
      const {
        onLabelChange,
        onInteractionStart,
        onInteractionEnd,
        onDataChange,
        ...cleanData
      } = data ?? {}
      return { ...rest, data: cleanData }
    }),
    edges: edges.map(({ data, ...rest }) => {
      const { onLabelChange, ...cleanData } = data ?? {}
      return Object.keys(cleanData).length > 0
        ? { ...rest, data: cleanData }
        : rest
    }),
  }
}

// --- Нормализация ----------------------------------------------------

/**
 * Приводит узлы с сервера или из файла к формату холста.
 *
 * Тип блока в файле может лежать в data.nodeType, в data.type или
 * в node.type (старый формат). Функции-колбэки в файле не хранятся,
 * поэтому подключаются заново.
 */
export function normalizeNodes(rawNodes, onLabelChange, interaction) {
  return rawNodes.map((node) => {
    const nodeType = node.data?.nodeType ?? node.data?.type ?? node.type
    const resolved =
      nodeType === 'gost' || !nodeType ? 'process' : nodeType

    // Размер по типу фигуры. Старые схемы сохранялись с общим размером
    // 150x60 для всех блоков — такое значение считаем нетронутым
    // дефолтом и заменяем на правильное для фигуры. Если пользователь
    // менял размер вручную, значение отличается и остаётся как есть.
    const size = defaultNodeSize(resolved)
    const savedWidth = node.width
    const savedHeight = node.height
    const width =
      savedWidth === undefined || savedWidth === DEFAULT_NODE_WIDTH
        ? size.width
        : savedWidth
    const height =
      savedHeight === undefined || savedHeight === DEFAULT_NODE_HEIGHT
        ? size.height
        : savedHeight

    return {
      ...node,
      // type — ключ карты nodeTypes, по нему выбирается компонент.
      type: resolved,
      // Размер фиксирован: иначе длинный текст растягивает блок
      // и ломает форму фигуры.
      width,
      height,
      data: {
        ...(node.data ?? {}),
        label: node.data?.label ?? node.label ?? '',
        nodeType: resolved,
        onLabelChange,
        ...(interaction ?? {}),
      },
    }
  })
}

/**
 * Допустимые id точек соединения.
 *
 * Схемы, сохранённые до появления боковых выходов, ссылались на
 * handle id из прошлой версии редактора ("h-" префикс и подобные).
 * Такие id больше не существуют, и ребро потеряло бы привязку,
 * поэтому незнакомые значения сбрасываются — React Flow сам выберет
 * ближайшую точку. Известные id нельзя сбрасывать: у ромба три
 * выхода, и без точного id связь прилипнет не к тому.
 */
const VALID_SOURCE_HANDLES = new Set(['out', 'out-left', 'out-right'])
const VALID_TARGET_HANDLES = new Set(['in'])

/** Приводит рёбра с сервера или из файла к формату холста. */
export function normalizeEdges(rawEdges, onLabelChange) {
  return rawEdges.map((edge) => {
    const { sourceHandle, targetHandle, ...rest } = edge

    // Пустой handle id допустим: React Flow выберет точку сам.
    const keepSource = !sourceHandle || VALID_SOURCE_HANDLES.has(sourceHandle)
    const keepTarget = !targetHandle || VALID_TARGET_HANDLES.has(targetHandle)

    return {
      ...EDGE_OPTIONS,
      ...rest,
      ...(keepSource ? { sourceHandle } : null),
      ...(keepTarget ? { targetHandle } : null),
      data: {
        // Всё содержимое data переносим как есть: там лежат и
        // segmentOffsets (смещения участков линии), и подпись.
        ...(edge.data ?? {}),
        onLabelChange,
      },
    }
  })
}

// --- Импорт JSON -----------------------------------------------------

/**
 * Проверяет, что содержимое JSON-файла похоже на схему.
 * Возвращает текст ошибки или null, если всё в порядке.
 */
export function validateImportedData(value) {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) {
    return 'Файл должен содержать объект с ключами nodes и edges.'
  }
  if (!Array.isArray(value.nodes)) {
    return 'В файле отсутствует массив nodes.'
  }
  if (!Array.isArray(value.edges)) {
    return 'В файле отсутствует массив edges.'
  }
  return null
}
