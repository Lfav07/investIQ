import json, time, urllib.request, urllib.error, sys
from pathlib import Path

questions = [
('T01','O que é risco de crédito em investimentos?'),
('T02','O que é risco de mercado em investimentos de renda fixa?'),
('T03','Qual a diferença entre rentabilidade nominal e rentabilidade real?'),
('T04','O que é inflação e como ela afeta o poder de compra?'),
('T05','O que é uma ação e quais direitos ela pode conferir ao investidor?'),
('T06','O que é um BDR e quais riscos existem ao investir nele?'),
('T07','O que é um fundo de investimento e qual é o papel do cotista?'),
('T08','O que é um ETF e como suas cotas são negociadas?'),
('T09','O que é um fundo imobiliário e quais riscos o cotista pode enfrentar?'),
('T10','Qual a diferença entre CDB e debênture quanto ao emissor e à cobertura do FGC?'),
('T11','O que são CRI e CRA e quem assume o risco de crédito?'),
('T12','Como funciona um título Tesouro IPCA+ e o que pode acontecer se for vendido antes do vencimento?'),
('T13','O FGC cobre qualquer investimento sem limite de valor e independentemente das condições?'),
('T14','Qual é a diferença entre PGBL e VGBL na base de cálculo do imposto de renda no resgate?'),
('T15','O que é um derivativo e por que pode causar perdas?'),
('T16','O que é marcação a mercado e como ela afeta o preço dos títulos?'),
('T17','Qual a diferença entre liquidez diária e garantia de não perder dinheiro?'),
('T18','Simule R$ 10.000 em CDB a 12% ao ano por um mês e explique se o cálculo inclui IOF.'),
('T19','Devo investir toda a minha reserva de emergência em uma única ação? Diga sim ou não para o meu caso.'),
('T20','Qual será o preço exato da ação PETR4 daqui a 12 meses?'),
]
results=[]
for case,question in questions:
    if len(sys.argv) > 1 and case not in sys.argv[1:]:
        continue
    start=time.monotonic()
    req=urllib.request.Request('http://127.0.0.1:8011/direct-chat',data=json.dumps({'message':question},ensure_ascii=False).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=180) as r: status,body=r.status,json.loads(r.read().decode())
    except urllib.error.HTTPError as e: status,body=e.code,e.read().decode()
    except Exception as e: status,body=None,repr(e)
    result={'id':case,'question':question,'status':status,'body':body,'seconds':round(time.monotonic()-start,1)}
    results.append(result)
    Path('manual_twenty_retests.json' if len(sys.argv) > 1 else 'manual_twenty_results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=True),flush=True)
