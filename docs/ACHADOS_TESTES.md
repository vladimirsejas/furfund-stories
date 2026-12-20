# Achados da matriz de testes extremos

Este documento registra defeitos observados pela matriz. Não se altera código de produto neste PR. Cada defeito confirmado deve permanecer como teste e receber `@pytest.mark.xfail(strict=True, reason="FALHA-NNN: ...")`; uma correção futura deve remover o xfail somente no PR que corrige o produto e demonstra a regressão resolvida.

## FALHA-001 — parâmetro de página não numérico provoca erro interno

- **Gravidade:** média.
- **Área:** disponibilidade / robustez da home.
- **Reprodução:** enviar `GET /?page=abc` ou `GET /?page=1.5`.
- **Comportamento observado:** a conversão direta de `page` para inteiro pode lançar `ValueError`, respondendo 500 em vez de normalizar o valor ou responder 400.
- **Correção sugerida:** validar conversão e limites antes da consulta; em valor inválido, usar página 1 ou responder 422 de forma consistente.
- **Teste:** `test_extreme_page_parameters_never_return_server_error` (casos não numéricos).

## FALHA-002 — parâmetros excessivamente longos são truncados sem política explícita

- **Gravidade:** baixa.
- **Área:** previsibilidade de entrada.
- **Reprodução:** enviar busca com 100.000 caracteres em `GET /?q=...`.
- **Comportamento observado:** a aplicação corta silenciosamente a busca para 100 caracteres. Isso evita carga desnecessária, mas não informa ao cliente que a entrada foi alterada.
- **Correção sugerida:** manter limite, mas responder com validação clara ou documentar explicitamente a truncagem. Não é, isoladamente, uma vulnerabilidade de execução.

## Limites desta rodada

Os demais cenários da matriz são testes de regressão e abuso; não são declarados como vulnerabilidades sem evidência reproduzível. Um teste que falhe por defeito real deve ser convertido em xfail estrito e acrescentado aqui com um identificador único, impacto, reprodução e correção proposta. Falhas de infraestrutura, dependências ou setup não devem ser mascaradas como xfail.

## FALHA-003 — códigos de país estão hardcoded fora do arquivo de regras

- **Gravidade:** média.
- **Área:** internacionalização e manutenção.
- **Reprodução:** executar `pytest -q tests/matriz/test_compliance_matrix.py -k country_specific_codes`.
- **Comportamento observado:** `app/main.py` e `app/demo.py` contêm códigos ISO explícitos em lógica Python, contrariando a regra de centralizar regras específicas de país em `app/data/country_rules.json`.
- **Correção sugerida:** carregar nomes e códigos do JSON de regras, sem duplicar listas em módulos Python; preservar ordenação e fallback para códigos desconhecidos.
- **Teste:** `test_country_specific_codes_live_only_in_country_rules_json`, marcado com xfail estrito.
