# Busca vetorial: valor inicial de K

Em um teste manual com a pergunta **“O que é diversificação de investimentos?”**, a busca com `K = 5` não retornou o trecho que explicava o conceito. Esse trecho apareceu na 6ª posição.

Para a implementação RAG, usar **K = 6 como valor inicial recomendado**. Esse resultado vem de uma única pergunta e não demonstra que K = 6 seja ideal para todo o corpus. Validar o valor com um conjunto mais amplo de perguntas e revisar o chunking e a ordenação dos resultados.
