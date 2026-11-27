import { useState } from 'react'
import { ArrowDownLeft, ArrowRight, BookOpen, CircleHelp, Menu, Plus, Sparkles, X } from 'lucide-react'
import { Chat } from './features/chat/Chat'
import { useSession } from './features/chat/session'

const suggestions = ['Como funciona o Tesouro Selic?', 'Qual a diferença entre CDB e CDI?', 'O que é diversificação?']
export default function App() {
  const [open, setOpen] = useState(false)
  const [initial, setInitial] = useState('')
  const [inChat, setInChat] = useState(false)
  const [version, setVersion] = useState(0)
  const reset = useSession(s => s.reset)
  const start = (question = '') => { reset(); setInitial(question); setVersion(v => v + 1); setInChat(true); setOpen(false) }
  const home = () => { reset(); setInitial(''); setInChat(false); setOpen(false) }
  return <div className="app-shell">
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`} aria-label="Navegação principal">
      <button className="brand" onClick={home} aria-label="InvestIQ, início"><span className="brand-mark">i<span>q</span></span><span>invest<span>IQ</span><small>SEU PONTO DE PARTIDA</small></span></button>
      <button className="new-chat" onClick={() => start()}><Plus size={18}/><span>Nova conversa</span><span className="new-arrow">↗</span></button>
      <div className="sidebar-label">EXPLORAR</div>
      <button className={`nav-item ${!inChat ? 'active' : ''}`} onClick={home}><span className="nav-icon">◈</span> Início</button>
      <button className={`nav-item ${inChat ? 'active' : ''}`} onClick={() => { setInChat(true); setOpen(false) }}><span className="nav-icon">◌</span> Conversa</button>
      <div className="sidebar-bottom"><div className="sidebar-note"><BookOpen size={17}/><p>Conhecimento é o primeiro passo para investir melhor.</p></div><div className="sidebar-meta">FEITO PARA APRENDER <span>✳</span></div></div>
    </aside>
    {open && <button className="overlay" aria-label="Fechar menu" onClick={() => setOpen(false)}/>}
    <main className="main"><header className="topbar"><button className="mobile-menu" onClick={() => setOpen(!open)} aria-label={open ? 'Fechar menu' : 'Abrir menu'}>{open ? <X/> : <Menu/>}</button><div className="breadcrumb">INVESTIQ <span>/</span> {inChat ? 'CONVERSA' : 'INÍCIO'}</div><div className="top-right"><span className="status-dot"/> SEU ESPAÇO DE APRENDIZADO</div></header>
      {inChat ? <Chat key={version} initial={initial} onNew={() => start()}/> : <div className="home-page"><div className="hero"><div className="hero-copy"><div className="eyebrow"><span/> FINANÇAS, COM MAIS CLAREZA</div><h1>Investir começa<br/>com <em>entender.</em></h1><p>Suas dúvidas sobre investimentos merecem respostas claras. Explore conceitos, descubra possibilidades e aprenda no seu ritmo.</p><button className="primary-button" onClick={() => start()}>Começar uma conversa <ArrowRight size={19}/></button></div><div className="hero-art" aria-hidden="true"><div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/><div className="art-center"><span>CONHECIMENTO</span><strong>↑</strong><small>UM PASSO DE CADA VEZ</small></div><div className="art-tag tag-one">01 / CURIOSIDADE</div><div className="art-tag tag-two">02 / CLAREZA</div><div className="art-spark">✳</div></div></div>
      <div className="section-heading"><div><span className="section-index">01 / POR ONDE COMEÇAR</span><h2>Uma boa pergunta abre caminhos.</h2></div><p>Escolha um assunto ou traga sua própria dúvida.</p></div><div className="suggestions">{suggestions.map((s,i) => <button className="suggestion" key={s} onClick={() => start(s)}><span className="suggestion-number">0{i+1} <ArrowDownLeft size={15}/></span><span>{s}</span><ArrowRight className="suggestion-arrow" size={19}/></button>)}</div><div className="home-footer"><div><Sparkles size={16}/><span>APRENDER É UM BOM INVESTIMENTO.</span></div><span>CONTEÚDO EDUCATIVO <CircleHelp size={14}/></span></div></div>}
    </main>
  </div>
}
