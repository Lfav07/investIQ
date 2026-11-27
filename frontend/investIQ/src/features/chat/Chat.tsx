import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ArrowRight, Plus, Sparkles } from 'lucide-react'
import { useChat } from './useChat'
import { useSession } from './session'
export function Chat({ initial, onNew }: { initial: string; onNew: () => void }) {
  const [input, setInput] = useState('')
  const messages = useSession(s => s.messages), mutation = useChat()
  const { mutate } = mutation
  const started = useRef(false), end = useRef<HTMLDivElement>(null)
  useEffect(() => { if (initial && !started.current) { started.current = true; mutate(initial) } }, [initial, mutate])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])
  function send(e: FormEvent) { e.preventDefault(); const text = input.trim(); if (!text || mutation.isPending) return; setInput(''); mutation.mutate(text) }
  return <div className="chat-page"><div className="chat-heading"><div><div className="section-index">SEU ESPAÇO PARA APRENDER</div><h1>Vamos conversar.</h1><p>Pergunte, explore e construa seu conhecimento.</p></div><button className="chat-new" onClick={onNew} disabled={mutation.isPending}><Plus size={16}/> Nova conversa</button></div>
    <div className="conversation" aria-live="polite" aria-label="Mensagens da conversa">{messages.length === 0 && <div className="empty-chat"><span className="empty-icon"><Sparkles size={25}/></span><h2>Qual é a sua dúvida de hoje?</h2><p>Pode perguntar sem receio. Estamos aqui para tornar o mundo dos investimentos mais compreensível.</p></div>}{messages.map(m => <div className={`message ${m.role}`} key={m.id}><div className="avatar">{m.role === 'assistant' ? 'iq' : 'VOCÊ'}</div><div className="message-body"><span className="message-label">{m.role === 'assistant' ? 'INVESTIQ' : 'VOCÊ'}</span><p>{m.content || (mutation.isPending && m.role === 'assistant' ? 'Pensando...' : '')}</p></div></div>)}{mutation.isError && <div className="error" role="alert">{mutation.error instanceof Error ? mutation.error.message : 'Ocorreu um erro. Tente novamente.'}</div>}<div ref={end}/></div>
    <form className="composer" onSubmit={send}><label className="sr-only" htmlFor="question">Sua pergunta</label><textarea id="question" placeholder="Escreva sua pergunta aqui..." value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); e.currentTarget.form?.requestSubmit() } }} rows={1} disabled={mutation.isPending}/><button aria-label="Enviar pergunta" disabled={!input.trim() || mutation.isPending}><ArrowRight size={20}/></button></form><div className="disclaimer">O InvestIQ tem fins educativos e não oferece recomendações personalizadas.</div></div>
}
