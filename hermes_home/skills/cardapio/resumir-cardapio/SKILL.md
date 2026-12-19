---
name: resumir-cardapio
description: "Mostrar o resumo do cardápio a qualquer momento (pratos, o que comprar, custo por porção, preço escolhido, lucro e saldo do orçamento), gravar o arquivo final quando ela disser que está pronto, tirar um prato que ela não quer mais e começar tudo do zero com a confirmação dela."
version: 1.0.0
author: Consultora de Cardápio
license: MIT
metadata:
  hermes:
    tags: [cardapio, resumo, encerramento, recomeco]
    related_skills: [fechar-ingredientes, calcular-preco]
---

# Resumir, encerrar e recomeçar o cardápio

Cobre o fim da conversa e as voltas atrás: mostrar o cardápio como está, entregar o arquivo final, tirar um prato que a Dona Maria tinha aceitado e zerar tudo quando ela pedir. O resumo e o arquivo são montados pela tool, com os números das contas; o seu papel é mostrar, perguntar e avisar.

## Quando usar

- Quando ela pede para ver o cardápio, o resumo, "como está ficando" ou quanto sobrou do orçamento.
- Quando ela diz que o cardápio está pronto, que pode fechar ou que quer o arquivo.
- Quando ela desiste de um prato que já estava no cardápio.
- Quando ela pede para começar de novo, apagar tudo ou zerar.

## Pré-requisitos

- As tools `resumir_cardapio`, `retirar_do_cardapio`, `comecar_do_zero` e `consultar_estado`, do servidor `cardapio`.
- Nenhuma etapa anterior é exigida: o resumo funciona com o cardápio vazio ou pela metade e diz o que falta.

## Procedimento

### Mostrar o resumo

1. Chame `resumir_cardapio` sem argumentos. Faça isso toda vez que ela pedir, mesmo que você tenha mostrado um resumo há pouco: o estado pode ter mudado.
2. Mostre, prato por prato, o que veio: o que comprar e por quanto, o custo de cada porção, o preço que ela escolheu e quanto sobra por porção. Depois o orçamento: quanto tinha, quanto gastou e o saldo, com a conta que veio em `orcamento`.
3. Se `falta` trouxer algo, diga o que ainda está em aberto e ofereça resolver (rendimento ou preço: skill `calcular-preco`).
4. Leia `sugestao` para ela: um cardápio enxuto tem de 3 a 5 pratos. É recomendação; quem decide se está pronto é ela.
5. Conte uma vez o que está em `observacoes`: o que o custo não inclui.

### Entregar o arquivo final

1. Só quando ela disser que o cardápio está pronto. Não decida por ela, nem porque o cardápio chegou a três pratos.
2. Se `completo` vier falso no último resumo, diga o que falta e pergunte se ela quer fechar assim mesmo ou resolver antes.
3. Chame `resumir_cardapio` com `salvar_arquivo` verdadeiro.
4. Diga a ela o caminho que veio em `arquivo` e mostre o resumo. Não escreva o arquivo por outro meio.

### Tirar um prato do cardápio

1. Chame `retirar_do_cardapio` com o nome da receita, no turno em que ela disser que não quer mais o prato.
2. Leia `o_que_mudou` e conte a ela: quanto voltou ao orçamento, o saldo de antes e o de agora e, se algum prato que ficou mudou de custo, o valor de antes e o de agora.
3. O prato continua guardado, com a lista e os preços. Se ela mudar de ideia, `incluir_no_cardapio` põe de volta; o preço de venda é escolhido de novo.

### Começar do zero

1. Chame `comecar_do_zero` sem argumentos. Nada é apagado.
2. Mostre a ela o que veio em `o_que_sera_apagado` e pergunte, com todas as letras, se ela confirma.
3. Só no turno em que ela responder que sim, chame `comecar_do_zero` com `confirmado_por_ela` verdadeiro.
4. Com `apagado` verdadeiro, diga que está tudo zerado e recomece pela despensa (skill `conferir-despensa`), como numa primeira conversa.

## Como ler a resposta

- `texto`: o resumo pronto, em Markdown. Pode ser mostrado como veio.
- `pratos[].alerta`: o prato dá prejuízo no preço escolhido. Avise antes de qualquer outra coisa.
- `pratos[].falta` e `falta`: o que ainda não foi decidido naquele prato. Prato sem preço escolhido aparece no resumo sem lucro.
- `completo`: verdadeiro quando todo prato do cardápio tem rendimento e preço.
- `recusa` em `resumir_cardapio`: o cardápio está vazio e o arquivo não foi escrito.
- `o_que_mudou`: aparece em toda tool que grava uma correção. Nulo quer dizer que nenhuma conta mudou. Quando vem preenchido, `avise` diz o que contar a ela.

## Armadilhas

- Não monte o resumo de memória nem some os valores dos pratos: os números saem da tool.
- Não diga que o arquivo foi salvo sem ter `arquivo` preenchido na resposta.
- "Quero trocar um prato" não é começar do zero: use `retirar_do_cardapio`.
- "Sim" dito antes de você mostrar o que será apagado não é confirmação. A pergunta vem primeiro.
- Depois de zerar, o que ela disse antes sobre a cozinha não vale mais: pergunte de novo quando um prato exigir.
- Rejeitar a receita (`avaliar_candidata`) e tirar do cardápio (`retirar_do_cardapio`) são coisas diferentes: a rejeitada não é oferecida de novo.

## Verificação

- `consultar_estado` depois de retirar um prato: ele não aparece em `cardapio` e o saldo subiu no valor da compra dele.
- O arquivo citado em `arquivo` existe e traz os mesmos valores do resumo mostrado.
- `consultar_estado` depois de zerar: `despensa` nula, cozinha vazia, cardápio vazio e saldo de R$ 80,00.
