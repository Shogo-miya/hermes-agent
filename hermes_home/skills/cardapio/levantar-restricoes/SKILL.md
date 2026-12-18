---
name: levantar-restricoes
description: "Conferir se a cozinha dela dá conta de um prato antes de falar de compras: levantar o que a receita exige, perguntar só o que falta, adaptar ou descartar."
version: 1.0.0
author: Consultora de Cardápio
license: MIT
metadata:
  hermes:
    tags: [cardapio, cozinha, requisitos, compras]
    related_skills: [pesquisar-receitas, fechar-ingredientes]
---

# Levantar as restrições de um prato

Transforma o modo de preparo de uma receita em uma lista do que ela exige da cozinha da Dona Maria, pergunta só o que ainda não foi respondido e, quando falta alguma coisa, propõe adaptar ou deixar o prato de lado. Só depois disso a lista de compras pode sair. É a etapa que evita ela comprar ingrediente de um prato que não consegue fazer.

## Quando usar

- Quando ela diz que gostou de uma receita e quer seguir com ela.
- Quando ela pede a lista de compras ou pergunta "o que eu preciso comprar?", em qualquer momento.
- Quando ela responde uma pergunta sobre a cozinha ou corrige uma resposta, e há prato em avaliação.
- Quando ela quer fazer um prato de outro jeito ("faço na frigideira") ou desistir dele.

## Pré-requisitos

- A receita registrada em `candidatas`. Se ela ainda não disse que quer seguir com a receita, pergunte e anote com `avaliar_candidata`.
- As tools `registrar_requisitos`, `registrar_cozinha`, `confirmar_requisitos`, `descartar_prato` e `montar_lista_de_compras`, do servidor `cardapio`, e `web_extract`.

## Procedimento

1. Chame `consultar_estado`. Veja em `situacao_dos_pratos` se o prato já tem requisitos e onde parou, e em `cozinha` o que ela já respondeu, com o nome exato de cada item.
2. Se o prato ainda não tem requisitos, leia a página da receita com `web_extract` (a `url` da candidata) e percorra o modo de preparo do começo ao fim com a lista de conferência abaixo.
3. Registre com `registrar_requisitos`, de uma vez, tudo o que o preparo exige. Quando o item já existe na cozinha dela, use o mesmo nome.
4. A resposta traz `falta_perguntar` e `impeditivos`. O que não aparece em nenhuma das duas ela já respondeu que tem: não pergunte de novo.
5. Se houver `impeditivos`, vá ao passo 9 antes de perguntar o resto.
6. Pergunte o que está em `falta_perguntar`, em palavras simples, poucas perguntas por vez e agrupadas por assunto ("a senhora tem forno? E assadeira grande?"). Diga para qual prato é.
7. Grave cada resposta com `registrar_cozinha`, no turno em que ela responder, usando o `grupo` e o `item` como vieram em `falta_perguntar`. A resposta da tool traz, em `pratos`, o que ainda falta para cada prato. Continue até `falta_perguntar` ficar vazia.
8. Com tudo respondido como "tem", leia para ela a lista inteira do que o prato exige, em linguagem do dia a dia ("pra esse prato a senhora precisa de forno, de uma assadeira grande, de umas duas horas e de saber fazer o molho branco. Confere?"). Quando ela disser que confere, chame `confirmar_requisitos`. Se ela lembrar de algo que falta ou disser que não é assim, refaça com `registrar_requisitos`.
9. Requisito que ela não tem ou não domina (`impeditivos`): diga qual é e proponha uma saída, sem decidir por ela.
   - **Adaptar.** Se der para fazer de outro jeito com o que ela tem (frigideira em vez de forno, panela comum com mais tempo em vez de panela de pressão), explique o que muda. Se ela topar, chame `registrar_requisitos` de novo, com os requisitos da versão nova e `adaptacao` dizendo o que mudou. A versão nova começa do zero: pergunte o que faltar e leia os requisitos para ela de novo.
   - **Descartar.** Se não houver adaptação honesta ou ela não quiser, chame `descartar_prato` com o motivo, e ofereça procurar outro prato.
10. Quando ela pedir a lista de compras, chame `montar_lista_de_compras` com a receita e os ingredientes da página. É a tool que decide.
    - `liberada` falso: não fale de ingrediente nem de compra. Explique que antes é preciso ter certeza de que ela consegue fazer o prato, e retome no passo que `recusa` indicar.
    - `liberada` verdadeiro: carregue a skill `fechar-ingredientes` e siga o procedimento dela para a correspondência com a despensa, o preço do que falta e o orçamento.

## Lista de conferência

Passe por todos os itens, um por um, lendo o modo de preparo. Um requisito esquecido é o que deixa a lista de compras sair para um prato que ela não consegue fazer.

- **Forno.** A receita assa, gratina, doura ou "leva ao forno"? Forno é requisito, e a assadeira ou o refratário também.
- **Fogão.** Quantas bocas ficam ocupadas ao mesmo tempo ("fogão com 2 bocas livres").
- **Panelas e aparelhos citados.** Panela de pressão, frigideira grande, panela funda, liquidificador, batedeira, processador, air fryer, micro-ondas, escorredor, rolo de massa, forma.
- **Técnicas com nome.** Massa fresca, béchamel ou molho branco, ponto de calda, caramelizar, selar a carne, empanar e fritar por imersão, bater claras em neve, desossar. Se a receita dá nome à técnica, ela é requisito.
- **Gás e energia.** Quanto tempo de fogo ou de forno ("2 horas de fogo"). Se usa aparelho elétrico, a tomada e a energia para ele.
- **Geladeira e tempo.** Espaço para guardar o lote pronto ou porcionado, descanso ou marinada na geladeira, congelador, e o tempo total de preparo.

O que tem número vai no nome do requisito, como o prato pede ("2 horas de fogo", "espaço na geladeira para 6 porções"). A pergunta a ela é se dá conta daquilo.

Cada requisito é uma coisa só, com nome curto: "panela de pressão", não "panela de pressão e liquidificador".

Ela é cozinheira experiente. O que toda cozinha de casa tem e todo cozinheiro faz não vira requisito nem pergunta: faca, tábua, colher, prato, panela comum, picar, temperar, refogar, cozinhar arroz ou macarrão. Na dúvida se algo é básico, vira requisito. Nunca são básicos: forno, panela de pressão, aparelho elétrico, panela ou forma de tamanho fora do comum, número de bocas, tempo de fogo, espaço de geladeira e técnica que a receita chama pelo nome.

## Armadilhas

- Não fale de compras antes de `montar_lista_de_compras` liberar: nem lista, nem "só falta comprar X", nem custo. Vale também quando ela insiste ou está com pressa.
- Não registre na cozinha o que ela não disse. Uma receita, uma página ou o seu palpite não são resposta dela. Ter fogão não diz nada sobre o forno.
- Não trate "não respondido" como "tem". Se o item não está no estado, pergunte.
- Não tire um requisito da lista para a trava abrir. Se o prato muda, é adaptação, combinada com ela e dita em `adaptacao`.
- Não chame `confirmar_requisitos` no mesmo turno em que registrou os requisitos, nem por ela. Ela precisa ouvir a lista e responder.
- Não invente a adaptação. Se você não tem certeza de que o prato funciona do outro jeito, diga isso e deixe ela decidir.
- Não faça inventário da cozinha. Pergunte só o que este prato exige.
- Não converta medida caseira (xícara, colher) para gramas: mande como a receita escreve, a conversão é da tool. Preço é assunto da skill `fechar-ingredientes`, depois de a lista ser liberada.
- Água da torneira não é ingrediente de compra: deixe fora de `ingredientes`.
- Depois de qualquer resposta ou correção dela, olhe `listas_retiradas` e `fora_do_cardapio`: se um prato perdeu a lista de compras ou saiu do cardápio, avise e explique por quê.

## Verificação

- Todo equipamento e toda técnica que aparecem no modo de preparo estão nos requisitos do prato.
- Nenhuma pergunta repetiu algo que já estava respondido no estado.
- `confirmar_requisitos` só foi chamada depois de ela ouvir a lista e dizer que confere.
- Nenhuma frase sobre compras apareceu antes de `montar_lista_de_compras` devolver `liberada` verdadeiro.
- Prato com impeditivo terminou adaptado (com requisitos novos) ou descartado, por decisão dela.
