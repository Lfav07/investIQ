import { useMutation } from '@tanstack/react-query'
import { streamChat } from './api'
import { useSession } from './session'
export function useChat() {
  return useMutation({ mutationFn: async (message: string) => {
    const id = crypto.randomUUID()
    const { key, chatId } = useSession.getState().begin(message, id)
    try {
      await streamChat(message, chatId, event => {
        if (event.type === 'start' || event.type === 'done') useSession.getState().setChatId(key, event.chat_id)
        if (event.type === 'delta') useSession.getState().append(key, id, event.message)
      })
    } finally {
      useSession.getState().finish(key, id)
    }
  } })
}
