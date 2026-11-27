type Event = { type: 'start' | 'done'; chat_id: string } | { type: 'delta' | 'error'; message: string }

export async function streamChat(message: string, chatId: string | undefined, onEvent: (event: Event) => void) {
  const response = await fetch('/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/x-ndjson' },
    body: JSON.stringify({ message, ...(chatId ? { chat_id: chatId } : {}) }),
  })
  if (!response.ok || !response.body) throw new Error('Não foi possível conectar ao assistente. Tente novamente.')

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let startedId: string | undefined
  let completed = false
  const invalid = () => new Error('Recebemos uma resposta inválida. Tente novamente.')
  const consume = (line: string) => {
    if (!line.trim()) return
    let event: Event
    try { event = JSON.parse(line) as Event } catch { throw invalid() }
    if (!event || typeof event !== 'object' || completed) throw invalid()
    if (event.type === 'start') {
      if (startedId || typeof event.chat_id !== 'string' || !event.chat_id || (chatId && event.chat_id !== chatId)) throw invalid()
      startedId = event.chat_id
    } else if (event.type === 'delta') {
      if (!startedId || typeof event.message !== 'string') throw invalid()
    } else if (event.type === 'done') {
      if (!startedId || event.chat_id !== startedId) throw invalid()
      completed = true
    } else if (event.type === 'error') {
      if (!startedId || typeof event.message !== 'string') throw invalid()
      throw new Error(event.message || 'Ocorreu um erro na conversa.')
    } else throw invalid()
    onEvent(event)
  }
  try {
    while (true) {
      const { value, done } = await reader.read()
      buffer += decoder.decode(value, { stream: !done })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      lines.forEach(consume)
      if (done) break
    }
    if (buffer.trim()) consume(buffer)
    if (!completed) throw new Error('A resposta foi interrompida. Tente novamente.')
  } catch (error) {
    await reader.cancel().catch(() => {})
    throw error
  } finally {
    reader.releaseLock()
  }
}
