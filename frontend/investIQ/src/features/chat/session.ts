import { create } from 'zustand'
export type Message = { id: string; role: 'user' | 'assistant'; content: string }
type Session = { generation: number; chatId?: string; messages: Message[]; setChatId: (id: string) => void; add: (message: Message) => void; append: (id: string, text: string) => void; removeEmpty: (id: string) => void; reset: () => void }
export const useSession = create<Session>(set => ({
  generation: 0, chatId: undefined, messages: [],
  setChatId: chatId => set({ chatId }),
  add: message => set(state => ({ messages: [...state.messages, message] })),
  append: (id, text) => set(state => ({ messages: state.messages.map(m => m.id === id ? { ...m, content: m.content + text } : m) })),
  removeEmpty: id => set(state => ({ messages: state.messages.filter(m => m.id !== id || m.content.length > 0) })),
  reset: () => set(state => ({ generation: state.generation + 1, chatId: undefined, messages: [] })),
}))
