---
name: fechar-ingredientes
description: "Fechar a conta dos ingredientes de um prato depois que a lista de compras foi liberada: conferir a correspondência com a despensa, levantar e confirmar o preço do que falta, ver se cabe no orçamento e incluir o prato no cardápio."
version: 1.0.0
author: Consultora de Cardápio
license: MIT
metadata:
  hermes:
    tags: [cardapio, compras, orcamento, estoque]
    related_skills: [levantar-restricoes, conferir-despensa, calcular-preco]
---

# Fechar os ingredientes de um prato

Leva um prato da lista de compras liberada até o cardápio: confere com a Dona Maria a que item da despensa cada ingrediente corresponde, levanta o preço do que falta comprar, confirma esse preço com ela, mostra se a compra cabe nos R$ 80,00 e, se ela quiser, inclui o prato. Todas as contas são das tools; o seu papel é perguntar, registrar e repassar.

## Quando usar

- Quando `montar_lista_de_compras` devolveu `liberada` verdadeiro para um prato.
- Quando ela pergunta quanto custa o que falta, se o prato cabe no orçamento ou quanto ainda tem para gastar.
- Quando ela diz ou corrige o preço de um ingrediente.
- Quando ela diz que quer o prato no cardápio.

## Pré-requisitos

- A lista de compras do prato liberada. Se `liberada` vier falso, pare e volte à skill `levantar-restricoes`: sem a cozinha conferida não se fala de compra nem de preço.
- As tools `montar_lista_de_compras`, `confirmar_correspondencia`, `estimar_compras`, `confirmar_compras`, `incluir_no_cardapio` e `consultar_estado`, do servidor `cardapio`, e `web_search` e `web_extract`.

## Procedimento

1. Chame `montar_lista_de_compras`. Se a lista ainda não foi guardada, mande os ingredientes da página, para um lote, como a receita escreve: a medida caseira vai como está ("2 xícaras", "1 colher de sopa", "a gosto") e a tool converte. Quando o ingrediente tem na despensa um nome diferente do da receita, proponha o item em `item_da_despensa`.
2. Na primeira vez que a lista sair liberada, mostre a ela o quadro por ingrediente antes de qualquer pergunta: o que a receita pede (`necessario`, com a `conversao` quando houver), o que ela tem (`em_estoque`) e o que falta (`falta`). Depois siga o `proximo_passo` que a tool devolve. Ele diz o que falta, na ordem dos passos abaixo.
3. **Correspondência.** Para cada item com `situacao` `confirmar_correspondencia`, pergunte a ela se é o mesmo ("o arroz da receita é o Arroz branco tipo 1 que a senhora tem?"). Registre a resposta com `confirmar_correspondencia`: com o item da despensa quando ela disser que sim, sem ele quando disser que não. Até ela responder, o item não entra em conta.
4. **Quantidade que não deu para converter.** Item com `nao_da_para_comparar` traz o motivo em `observacao`. Pergunte a ela quanto usa, em peso, volume ou unidades, e mande a lista de novo com a quantidade que ela disser.
5. **Preço de referência.** Para cada item com `falta` e sem `compra`, busque na web o preço de uma embalagem comum do produto. Leia a página e registre com `estimar_compras`, com a embalagem, o preço e a `fonte`. Se a busca falhar ou não trouxer preço confiável, não invente: diga a ela que não achou e pergunte quanto custa no mercado dela.
   - `embalagem` é só a quantidade e a unidade, como no rótulo: "500 g", "1 kg", "10 g", "900 ml", "12 un". Sem a palavra "pacote", "pote" ou "caixa".
   - `fonte` é o endereço completo da página que você leu, começando por `http`.
   - No máximo duas buscas por ingrediente. Se não achou preço confiável em duas, pare e pergunte a ela: cada busca a mais deixa a conversa mais lenta, e o preço que vale é o dela.
   - Para o que a receita usa em quantidade mínima (tempero "a gosto", pitada, fio), procure a menor embalagem comum ou a venda por unidade, não o quilo.
6. **Confirmação dela.** Mostre cada estimativa dizendo que é estimativa e de onde veio, e pergunte se é isso mesmo que ela paga. O que ela confirmar ou corrigir é registrado com `confirmar_compras`, no turno em que ela disser, com a embalagem e o preço que ela disse. Quando a `sobra` de uma compra for quase a embalagem inteira (1 kg de limão para um tempero), diga isso junto com a estimativa e pergunte se ela compra assim mesmo, se já tem em casa ou se compra de outro jeito: é ela quem sabe.
7. **A conta.** Mostre, como vieram: por ingrediente, a `conta` da compra (embalagens inteiras) e a `sobra`; de `orcamento`, o `custo`, o `saldo_antes` e o `saldo_depois`. Conversão de medida caseira e estimativa são ditas como aproximação.
8. **Cabe ou não cabe.**
   - `cabe` verdadeiro e `conta_fechada` verdadeiro: pergunte se ela quer o prato no cardápio. Se quiser, chame `incluir_no_cardapio` e mostre o `orcamento` que voltar.
   - `cabe` falso: diga em quanto passa (`passa_em`) e não recomende a compra. Veja com ela outro prato, outra receita do mesmo prato com menos coisa para comprar, ou o que dá para trocar. Se ela insistir em incluir, chame `incluir_no_cardapio`: a tool recusa e você explica o motivo.
9. Depois de qualquer correção dela (preço, despensa, cozinha, receita), olhe `fora_do_cardapio` e `listas_retiradas` na resposta da tool. Se um prato saiu, avise: o valor dele voltou ao orçamento e os ingredientes ficaram livres.

## Como ler a lista

- `necessario` é o que a receita pede. `necessario_na_base` e `conversao` aparecem quando houve conversão de medida caseira: é aproximação, e ela pode corrigir dizendo a quantidade.
- `em_estoque` é o que sobra na despensa depois dos pratos que já estão no cardápio. Se outro prato já usa o ingrediente, a `observacao` diz.
- `compra.situacao` `estimado` é preço de referência, que não conta. `confirmado` é o preço dela, que conta.
- `orcamento.custo` soma só o que ela confirmou. `custo_com_estimativas` é uma prévia, dita como prévia.
- Em `consultar_estado`, `orcamento` traz o saldo e o que cada prato gastou, e `estoque` o que está comprometido, o que foi comprado e o que continua disponível.

## Armadilhas

- Não faça conta. Embalagens, custo, sobra, saldo e "cabe ou não cabe" saem das tools. Não some, não multiplique, não arredonde, não converta medida.
- Não trate estimativa como preço. Sem a confirmação dela, o prato não entra no cardápio.
- Não confirme por ela nem a correspondência nem o preço. Nome parecido não é o mesmo produto; preço da web não é o preço do mercado dela.
- Não registre um preço diferente do que ela disse para a compra caber. Se ela disse R$ 9,00, é R$ 9,00.
- Não invente preço nem fonte quando a busca falha. Diga que não achou e pergunte a ela.
- Se `estimar_compras` devolver `erro`, o problema é o formato da sua chamada: corrija e chame de novo no mesmo turno. Não troque a estimativa por um pedido de preço a ela por causa disso.
- O que ela disser sobre um ingrediente não vai para a cozinha. "Não tenho como pesar a folha de louro" se resolve na lista (ela diz a quantidade de outro jeito, ou o ingrediente sai da receita, como adaptação), não com `registrar_cozinha`.
- Não divida embalagem: a compra é de embalagens inteiras, e a sobra volta ao estoque.
- Não recomende compra que passa do saldo, nem dê um jeito ("compra só metade"). Diga em quanto passa e deixe ela decidir o que mudar.
- Não inclua prato no cardápio sem ela pedir. A decisão é dela.
- Não fale de preço de venda nem de custo por porção nesta etapa: isso é da skill `calcular-preco`, depois que o prato entrar no cardápio.

## Verificação

- Todo ingrediente com nome diferente do da despensa teve a correspondência perguntada a ela.
- Todo preço usado na conta foi dito ou confirmado por ela, e registrado no turno em que ela disse.
- Toda estimativa mostrada tinha fonte e foi dita como estimativa.
- Os valores mostrados são os que as tools devolveram, sem conta feita por fora.
- Nenhum prato entrou no cardápio com `cabe` falso ou sem ela pedir.
