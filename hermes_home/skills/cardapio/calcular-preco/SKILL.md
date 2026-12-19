---
name: calcular-preco
description: "Calcular o custo dos ingredientes (CMV) de um prato do cardápio, por lote e por porção, mostrar a conta passo a passo, o preço mínimo e dois ou três cenários de preço, explicar a margem em palavras simples e registrar o preço que ela escolher."
version: 1.0.0
author: Consultora de Cardápio
license: MIT
metadata:
  hermes:
    tags: [cardapio, cmv, preco, margem]
    related_skills: [fechar-ingredientes, resumir-cardapio]
---

# Calcular o custo e o preço de um prato

Leva um prato que já está no cardápio até o preço de venda: confirma com a Dona Maria quantas porções o lote rende, mostra quanto custa cada porção, ingrediente por ingrediente, diz o preço mínimo, propõe cenários de preço e grava o que ela escolher. Todas as contas são das tools; o seu papel é perguntar, mostrar e explicar.

## Quando usar

- Quando um prato acabou de entrar no cardápio (`incluir_no_cardapio` devolveu `incluido` verdadeiro).
- Quando ela pergunta quanto custa fazer um prato, cada marmita ou cada porção.
- Quando ela pergunta por quanto vender, quanto sobra, ou quanto a plataforma fica.
- Quando ela escolhe ou troca o preço de um prato.

## Pré-requisitos

- O prato no cardápio. Prato que ainda não entrou não tem custo nem preço: `calcular_preco` devolve `recusa`. Nesse caso volte à skill `fechar-ingredientes`.
- As tools `confirmar_rendimento`, `calcular_preco`, `escolher_preco` e `consultar_estado`, do servidor `cardapio`.

## Procedimento

1. **Rendimento.** Antes de qualquer número por porção, pergunte quantas porções o lote rende na cozinha dela. Diga o que a página da receita informa e pergunte se vale para o tamanho da marmita que ela vende ("a receita diz que rende 6 porções; na marmita que a senhora vende, dá 6 mesmo?"). Registre a resposta com `confirmar_rendimento`, no turno em que ela disser, com o número dela. Se a página não informa, só pergunte.
2. **A conta.** Chame `calcular_preco` (a resposta de `confirmar_rendimento` já traz o mesmo cálculo). Mostre passo a passo, como veio:
   - cada parcela de `cmv.parcelas`: o ingrediente, a quantidade usada, o custo unitário com a `conta_do_custo_unitario` e o subtotal com a `conta`;
   - o custo do lote (`cmv_do_lote`, `conta_do_lote`) e o custo de cada porção (`cmv_por_porcao`, `conta_por_porcao`).
   Quando `origem` não for `despensa`, diga de onde veio: da compra deste prato ou da sobra da compra de outro. Quando houver `aproximacao`, diga que aquela quantidade é aproximada. Se `nota_de_arredondamento` vier preenchida, repasse.
3. **O que é CMV.** Na primeira vez, explique: é o custo só dos ingredientes de uma porção. Depois pode chamar de "custo dos ingredientes".
4. **O que a conta não tem.** Uma vez por conversa, conte o que está em `observacoes`: a conta não inclui embalagem, gás, entrega nem o tempo dela, e não desconta perdas no preparo. Não calcule esses custos. A tool manda esse aviso em toda resposta, e isso não é motivo para repetir: se você já contou nesta conversa, não conte de novo, a não ser que ela pergunte.
5. **Preço mínimo.** Mostre `preco_minimo`: é o menor preço em que ela não perde dinheiro, porque a plataforma fica com 10% do que o cliente paga. Mostre a `conta_do_preco`.
6. **Cenários.** Mostre os de `cenarios`, um por vez ou em lista curta. Todo cenário sai com os quatro valores juntos, já na primeira vez: o `preco`, quanto a plataforma fica (`plataforma_fica`), quanto ela recebe (`ela_recebe`) e o `lucro` ("a R$ 15,00: a plataforma fica com R$ 1,50, a senhora recebe R$ 13,50 e sobram R$ 4,50 depois dos ingredientes"). Só o preço e o lucro não bastam: sem a parte da plataforma, ela não vê por que o lucro não é o preço menos o custo. Explique a margem com `de_cada_10_reais`: "de cada R$ 10 que o cliente paga, R$ 3,00 ficam com a senhora".
7. **Outro preço ou outra margem.** Se ela tiver um preço em mente ("e se eu vender a 18?") ou pedir outra margem, chame `calcular_preco` de novo com `precos` ou `margens`. Não faça a conta de cabeça.
8. **A escolha.** Pergunte qual preço ela quer. Você pode dizer qual recomendaria e por quê; quem decide é ela. Quando ela disser, grave com `escolher_preco`, no mesmo turno, com o valor que ela disse, e confirme lendo `preco_escolhido`.
9. **Prejuízo.** Se um cenário ou o preço escolhido vier com `alerta`, conte a ela quanto perde por porção e qual é o preço mínimo. Se ela mantiver, o preço fica gravado: a decisão é dela.

## Como ler a resposta

- `cmv` é do lote inteiro e da porção. Tudo o que é por porção depende do rendimento que ela confirmou.
- No custo entra só a quantidade que o prato usa. A embalagem inteira que ela comprou já foi abatida do orçamento; a sobra fica no estoque e não pesa neste prato.
- Cada campo de valor tem ao lado a conta que o gerou (`conta`, `conta_do_preco`, `conta_do_lucro`...). Um valor que aparece com mais casas dentro de uma conta (R$ 3,167) é o valor exato que entrou nela; o que se mostra a ela como resultado é o campo principal, em centavos.
- O preço calculado é sempre arredondado para cima, e a parte da plataforma é arredondada ao centavo: por isso a conta mostra "arredondado para cima".
- Em `consultar_estado`, `precos` traz o resumo de cada prato do cardápio e, em `falta`, o que ainda não foi feito.

## Armadilhas

- Não faça conta. Custo, preço mínimo, preço de cada cenário, parte da plataforma, o que ela recebe e lucro saem das tools. Não some, não multiplique, não divida, não arredonde, não "ajuste" um valor para ficar redondo.
- Não calcule nada por porção antes de ela confirmar o rendimento, e não confirme por ela.
- Não escolha o preço por ela nem grave um preço diferente do que ela disse.
- Não fale de custo ou preço de prato que não está no cardápio.
- Não despeje a tabela inteira de uma vez. Uma parte por vez: o custo, depois o mínimo, depois os cenários.
- Não use "CMV", "margem" ou "markup" sem explicar na primeira vez.
- Não invente os custos que a conta não tem (gás, embalagem). Só avise que existem.
- Se um prato saiu do cardápio (`fora_do_cardapio`), o preço escolhido dele foi junto: avise.

## Verificação

- O rendimento usado foi dito ou confirmado por ela, e gravado no turno em que ela disse.
- Todo número mostrado saiu de `calcular_preco`, `confirmar_rendimento`, `escolher_preco` ou `consultar_estado`, sem conta feita por fora.
- A conta foi mostrada ingrediente por ingrediente, e ela consegue refazer à mão.
- O preço gravado é o que ela escolheu, no turno em que escolheu.
- Ela ouviu, uma vez só, o que a conta não inclui.
- Cada cenário mostrado trouxe o preço, a parte da plataforma, o que ela recebe e o lucro.
