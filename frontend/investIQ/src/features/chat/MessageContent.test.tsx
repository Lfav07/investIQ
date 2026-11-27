import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { MessageContent } from './MessageContent'

describe('MessageContent', () => {
  it('renders financial answers with formatting, tables, links and line breaks', () => {
    const content = '## Comparação\n\n**CDB**\nSaldo: R$ 100\n\n| Produto | Valor |\n| --- | --- |\n| CDB | R$ 100 |\n\n[BCB](https://www.bcb.gov.br)'
    const html = renderToStaticMarkup(<MessageContent role="assistant" content={content}/>)
    expect(html).toContain('<h2>Comparação</h2>')
    expect(html).toContain('<strong>CDB</strong><br/>')
    expect(html).toContain('<table>')
    expect(html).toContain('<td>R$ 100</td>')
    expect(html).toContain('href="https://www.bcb.gov.br"')
  })

  it('does not render raw HTML or unsafe links in assistant output', () => {
    const html = renderToStaticMarkup(<MessageContent role="assistant" content={'<script>alert(1)</script> [link](javascript:alert(1))'}/>)
    expect(html).not.toContain('<script>')
    expect(html).not.toContain('href="javascript:')
  })

  it('keeps user messages as literal text', () => {
    const html = renderToStaticMarkup(<MessageContent role="user" content={'**CDB** <script>alert(1)</script>'}/>)
    expect(html).toContain('**CDB**')
    expect(html).toContain('&lt;script&gt;')
    expect(html).not.toContain('<strong>')
  })
})
