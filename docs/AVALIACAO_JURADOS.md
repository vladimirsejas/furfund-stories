# Avaliação independente — competição FurFund Stories

Esta avaliação é documental e crítica. Não substitui uma banca real nem atribui mérito científico a resultados que ainda não existem. O notebook público de Data Science e Modelagem ainda não foi produzido; portanto, esse critério recebe nota zero nesta fotografia do projeto.

## Rubrica aplicada

Data Science e Modelagem 30%; Impacto e Viabilidade 30%; Funcionalidade e UX 20%; Custo e Margem Operacional 10%; Texto e Vídeo 10%. Cada nota abaixo vai de 0 a 10. Nota ponderada = soma de nota × peso.

## Cinco vozes de jurados

### 1. Cientista de dados rigoroso

| Critério | Nota |
|---|---:|
| Data Science e Modelagem (30%) | 0 |
| Impacto e Viabilidade (30%) | 5 |
| Funcionalidade e UX (20%) | 6 |
| Custo e Margem Operacional (10%) | 7 |
| Texto e Vídeo (10%) | 4 |
| **Nota ponderada** | **3,9/10** |

**Parecer:** hoje existe uma aplicação de apoio a entidades, não uma demonstração de ciência de dados. Sem notebook, dados rastreáveis, definição do alvo, baseline, validação, métricas, análise de erro e limitações, não há modelo para avaliar. Não confundir quantidade de testes de software com evidência de qualidade preditiva.

**Três maiores fraquezas**
1. Notebook e comparação de modelos ainda ausentes.
2. Ausência de protocolo de validação e prevenção de vazamento de dados documentado.
3. Falta de análise de viés, calibração e validade fora da população de treino.

**Três perguntas difíceis**
1. Qual é exatamente a variável-alvo, como foi rotulada e qual o risco de viés de seleção?
2. Como o autor separará treino, validação e teste para impedir vazamento temporal ou por entidade?
3. Qual baseline simples o modelo precisa superar, com quais intervalos de confiança e análise por subgrupo?

### 2. Especialista em impacto social e ONGs

| Critério | Nota |
|---|---:|
| Data Science e Modelagem (30%) | 0 |
| Impacto e Viabilidade (30%) | 7 |
| Funcionalidade e UX (20%) | 6 |
| Custo e Margem Operacional (10%) | 7 |
| Texto e Vídeo (10%) | 5 |
| **Nota ponderada** | **4,9/10** |

**Parecer:** a ponte entre doadores e organizações responde a uma necessidade plausível. O cuidado em não receber dinheiro e em alertar doadores é positivo. Ainda falta evidência de adoção real, governança operacional e mecanismos sustentáveis de verificação. O risco de fraude não desaparece porque a plataforma publica um aviso.

**Três maiores fraquezas**
1. Impacto ainda não medido com organizações ou doadores reais.
2. Verificação humana e tratamento de denúncias podem virar gargalo.
3. Não há demonstração de como a plataforma evita exclusão de entidades pequenas e sem documentação digital.

**Três perguntas difíceis**
1. Como uma entidade pequena, legítima e sem presença digital comprova existência sem ser injustamente excluída?
2. Quem responde a uma denúncia, em quanto tempo e com qual trilha de auditoria?
3. Como provar que a plataforma aumentou ajuda efetiva sem alegar causalidade a partir de histórias ou cliques?

### 3. Engenheiro de produto e UX

| Critério | Nota |
|---|---:|
| Data Science e Modelagem (30%) | 0 |
| Impacto e Viabilidade (30%) | 6 |
| Funcionalidade e UX (20%) | 7 |
| Custo e Margem Operacional (10%) | 7 |
| Texto e Vídeo (10%) | 5 |
| **Nota ponderada** | **4,8/10** |

**Parecer:** a escolha de FastAPI, templates e HTML simples reduz complexidade. Fluxos essenciais existem, mas a experiência precisa ser validada com pessoas e dispositivos diversos. Acessibilidade não se prova apenas por renderizar HTML; precisa de navegação por teclado, leitores de tela, foco, contraste e testes reais.

**Três maiores fraquezas**
1. Sem testes de usabilidade observados, as hipóteses de UX seguem hipóteses.
2. O fluxo de denúncia e o aviso de pagamento precisam de hierarquia e compreensão verificadas.
3. Estados vazios, falhas de rede e recuperação de erros merecem validação de ponta a ponta.

**Três perguntas difíceis**
1. Uma pessoa com leitor de tela consegue identificar a entidade, entender o risco e denunciar sem ajuda?
2. O que acontece se a conexão cair durante upload ou envio de denúncia?
3. Quais decisões de interface foram tomadas com evidência, e quais ainda são suposições do autor?

### 4. Auditor de custo e hospedagem

| Critério | Nota |
|---|---:|
| Data Science e Modelagem (30%) | 0 |
| Impacto e Viabilidade (30%) | 6 |
| Funcionalidade e UX (20%) | 6 |
| Custo e Margem Operacional (10%) | 8 |
| Texto e Vídeo (10%) | 5 |
| **Nota ponderada** | **4,7/10** |

**Parecer:** arquitetura monolítica e SQLite são escolhas razoáveis para começar. Docker facilita reprodução. Porém, hospedagem gratuita não deve receber dados reais; persistência, backup, recuperação, armazenamento de fotos, limites e custos precisam ser demonstrados. Um plano gratuito pode dormir, limitar tráfego ou perder armazenamento efêmero.

**Três maiores fraquezas**
1. Ausência de medição real de custo por 1.000 usuários.
2. Política de retenção, backup externo e recuperação de desastre ainda precisa de evidência operacional.
3. Capacidade sob concorrência e armazenamento de mídia não foram medidos em produção.

**Três perguntas difíceis**
1. Qual é o custo mensal medido para 1.000 usuários ativos e qual hipótese domina esse custo?
2. Qual RPO/RTO o projeto promete e como foi testada a restauração?
3. O que acontece quando o armazenamento persistente ou a instância gratuita deixa de estar disponível?

### 5. Avaliador de texto e vídeo

| Critério | Nota |
|---|---:|
| Data Science e Modelagem (30%) | 0 |
| Impacto e Viabilidade (30%) | 6 |
| Funcionalidade e UX (20%) | 6 |
| Custo e Margem Operacional (10%) | 6 |
| Texto e Vídeo (10%) | 4 |
| **Nota ponderada** | **4,8/10** |

**Parecer:** a proposta é comunicável, mas ainda precisa de narrativa de competição apoiada em evidência. O vídeo e o texto final não podem prometer previsão de risco sem modelo e validação. É essencial distinguir demonstração fictícia, funcionalidade disponível e plano futuro.

**Três maiores fraquezas**
1. Vídeo final e narrativa de resultados ainda não estão entregues.
2. A contribuição de IA não está demonstrada empiricamente.
3. Falta condensar a proposta em problema, método, evidência, limites e impacto mensurável.

**Três perguntas difíceis**
1. Em três minutos, qual evidência concreta prova que isto é mais do que um CRUD bem construído?
2. Quais funcionalidades são reais hoje e quais são apenas roadmap?
3. Que afirmação do texto pode ser verificada por um avaliador independente?

## Cinco vozes de desenvolvedores de hackathon

### Dev 1 — instalação em dez minutos
Consegue reconhecer a stack e o Docker como pontos positivos. Tentaria seguir README, configurar ambiente e iniciar a aplicação. Desistiria se variáveis obrigatórias, migrações ou armazenamento persistente exigissem adivinhação. Admiraria um comando reproduzível, dados de demonstração claramente fictícios e um health check que realmente respondesse.

### Dev 2 — segurança e histórico
Procuraria segredos no histórico, credenciais padrão, arquivos .env, tokens, chaves e dados pessoais. Não confunde ausência de segredo no HEAD com ausência no histórico. Desistiria diante de credencial funcional exposta ou instruções inseguras. Admiraria histórico limpo, rotação documentada e política clara de divulgação de vulnerabilidades. Esta avaliação não afirma que o histórico foi auditado exaustivamente.

### Dev 3 — qualidade de código
Observaria separação entre rotas, modelos, segurança e persistência; avaliaria legibilidade, validação, tratamento de erros e migrações. Desistiria diante de lógica duplicada, permissões inconsistentes ou alterações de schema sem migração. Admiraria testes de regressão que reproduzem defeitos reais e correções pequenas e rastreáveis.

### Dev 4 — testes e confiabilidade
Executaria pytest, verificaria os três jobs, repetibilidade e isolamento dos testes. Desistiria se a suíte dependesse de estado externo, mascarasse falhas com xfail amplo ou fosse verde sem cobrir o fluxo real. Admiraria xfail estrito com identificador, reprodução e remoção apenas após correção comprovada. Contagem alta, por si só, não prova cobertura útil.

### Dev 5 — documentação e produto
Tentaria entender em poucos minutos quem usa o sistema, o que ele não faz, como denunciar e como instalar. Desistiria se demonstração e uso real fossem confundidos ou se o aviso de segurança ficasse escondido. Admiraria documentação honesta, limites explícitos, licença clara e um fluxo simples de ponta a ponta.

## Síntese da banca simulada

A principal lacuna é inequívoca: **Data Science e Modelagem está sem entrega verificável**. O produto tem uma base funcional e escolhas técnicas pragmáticas, mas precisa demonstrar impacto, usabilidade, custo medido e contribuição de IA antes de reivindicar maturidade competitiva. As notas são uma simulação crítica, não uma previsão de resultado oficial.
