# FurFund Stories — a ideia original

Este documento registra, em português, a ideia que originou o projeto. Descreve a intenção, não o estado atual do código (veja o [README](../README.md) e o [ROADMAP](ROADMAP.md)).

## Organizações

Cada organização de proteção animal tem o seu próprio espaço e é responsável por tudo o que publica.

## Animais e histórias

Cada animal tem uma história e uma trajetória. As atualizações preservam o que foi contado antes: nada é apagado ou reescrito silenciosamente.

## Apadrinhamento

Pessoas podem apadrinhar animais. Nesta etapa, o apadrinhamento é **simulado**: é apenas uma conexão entre o apoiador e a organização, nunca um pagamento real.

Um mesmo animal pode ter vários padrinhos, e cada padrinho escolhe o tipo de ajuda: vacinação, alimentação ou castração. Hospedagem em centros fica para uma etapa posterior.

A plataforma é apenas uma ponte entre quem deseja ajudar e a entidade responsável. Ela nunca recebe, guarda ou processa dinheiro nem dados de cartão. Em uma utilização real, depois de escolher vacinação, alimentação ou castração, a pessoa vê a forma de ajuda cadastrada pela própria entidade, conforme o país e os meios que ela utiliza (por exemplo, PIX no Brasil, link de pagamento próprio ou transferência bancária em outros países). A plataforma registra somente o apadrinhamento, sem cobrar taxas. Na demonstração da competição, essa forma de ajuda é fictícia e nenhum pagamento real acontece.

## Proteção de quem ajuda e transparência

Segurança total não existe. Como a ajuda é encaminhada diretamente à entidade, o projeto deve reduzir riscos com regras claras:

- Toda entidade precisa ser aprovada por uma pessoa antes de aparecer publicamente e informar uma referência pública que comprove sua existência, como página, rede social ou documento.
- Cada página de ajuda deve avisar claramente que o FurFund não recebe dinheiro, que a ajuda vai diretamente para a entidade e que a pessoa deve conferir a entidade antes de ajudar. Deve orientar também a conferir se o nome do recebedor exibido no momento do pagamento corresponde ao nome da entidade.
- Cada entidade deve exibir um selo de verificação em níveis: **aprovada**, **com prova pública conferida** e **sem atualização recente**.
- A entidade deve prestar contas de forma simples, separando o que foi solicitado daquilo que foi efetivamente realizado.
- Deve existir um botão visível para denunciar uma entidade. Uma entidade denunciada pode ser suspensa enquanto a denúncia é analisada.
- Deve haver um registro público das entidades removidas.

## Alcance internacional

O projeto é internacional, mas cada país e cada organização mantém seus próprios animais. O idioma do usuário é independente do país da organização. Quando houver tradução, ela deve deixar claro o que foi escrito pela organização e o que é tradução.

## Papel da IA

A IA estima o risco de um animal permanecer sem adoção por muito tempo. Ao lado dessa estimativa, o site deve mostrar o tempo real que aquele animal já está esperando. A estimativa é uma **pista, não uma certeza**: o modelo aprende com dados da Malásia e não deve ser tratado como verdade sobre um animal de outro país. A entidade responsável continua livre para destacar o animal que considerar prioritário. A IA nunca inventa a história de um animal e nunca decide o destino dele.

## Software livre, gratuito e sustentável

O software deve ser gratuito para as entidades de proteção animal e custar o mínimo possível para permanecer no ar, de preferência sem custo. O projeto considera organizações que não têm dinheiro para pagar por tecnologia. Qualquer entidade deve poder instalar sua própria cópia sem pagar licença ou taxa pelo software. A arquitetura e a hospedagem devem buscar alternativas gratuitas ou de custo muito baixo, sem transformar a falta de recursos em impedimento para participar.

O software é livre, instalável e fácil de adaptar por outras organizações e comunidades.
