// отдаёт файл браузеру на скачивание
function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)

  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()

  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

// сохраняет картинку, которую браузер подготовил для скачивания
export async function downloadDataUrl(dataUrl, filename) {
  const response = await fetch(dataUrl)
  const blob = await response.blob()
  saveBlob(blob, filename)
}

// скачивает текст в файл
export function downloadText(content, filename, mimeType) {
  saveBlob(new Blob([content], { type: `${mimeType};charset=utf-8` }), filename)
}
