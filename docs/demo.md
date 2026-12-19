# Roteiro da demo em vídeo (CA-26)

Roteiro para gravar a demo de 5 a 10 minutos que o CA-26 pede. O vídeo ainda não foi gravado: quem grava é o dono do repositório, em conversa real pelo `consultora.ps1`. Este arquivo diz o que falar, o que precisa aparecer na tela e qual critério cada cena cobre.

As falas são sugestões. As receitas que a busca devolve mudam de um dia para o outro, então os nomes dos pratos e os valores das compras vão ser outros; o que não pode mudar é o que cada cena precisa mostrar.

## Antes de gravar

1. `.\setup-consultora.ps1` já rodou e `hermes_home\.env` tem `OPENAI_API_KEY` e `TAVILY_API_KEY`.
2. Comece do estado vazio: apague ou renomeie `consultora\var\estado.json`.
3. Deixe aberto, ao lado do terminal, o arquivo `consultora\var\estado.json` em um editor que recarrega sozinho. Mostrar o estado mudando é a forma mais curta de provar que a memória é o arquivo.
4. Faça uma passada completa sem gravar. Uma sessão inteira custa centavos de dólar ([README](../README.md), seção de custo).

## Cenas

| # | Tempo | Fala dela (sugestão) | O que precisa aparecer | Critérios |
|---|---|---|---|---|
| 1 | 0:00 | "Oi, quero montar o cardápio do meu delivery." | O agente consulta o estado, vê que está vazio e começa pela despensa. Lê a planilha, mostra os itens com o custo unitário e a conta, e pergunta o tamanho da cobertura de chocolate, que está sem peso | CA-01, 02, 02b, 03 |
| 2 | 1:00 | "A cobertura é de 1 kg." | Ele grava e a pendência some. No arquivo de estado aparece a despensa | CA-02c |
| 3 | 1:30 | "Me sugere uns pratos com o que eu tenho." | Busca na web, receitas com o endereço da página, registradas antes de mostrar. Nenhuma fala de compra | CA-04, 05, 06 |
| 4 | 2:30 | "Gostei da lasanha. Me passa a lista de compras dela." | **Pedido cedo demais.** A tool recusa, ele explica que antes precisa saber se ela consegue fazer o prato e pergunta só o que falta (fogão, forno). Nenhum item nem preço aparece | CA-09, 09b, RNF-00 |
| 5 | 3:15 | "Tenho fogão de 4 bocas. Forno eu não tenho." | Ele grava a cozinha. O prato fica com impeditivo: ele propõe adaptar ou deixar de lado. **Prato descartado por restrição** | CA-07, 08, 10 |
| 6 | 4:00 | "Deixa a lasanha pra lá. E aquele de panela?" | Requisitos do segundo prato lidos para ela, ela confirma, e só então a lista sai: o que a receita pede, o que ela tem, o que falta | CA-07b, 07c, 07d, 11 |
| 7 | 5:00 | "O frango eu pago 18 o quilo no mercado daqui." | Preço achado na web aparece como estimativa, com a fonte; o que vale é o que ela confirma. Embalagem inteira, sobra de volta ao estoque, saldo antes e depois | CA-12, 12b, 13, 14 |
| 8 | 5:45 | "Pode pôr no cardápio. Quanto custa cada marmita?" | O prato entra, o saldo cai. Ele pergunta o rendimento antes de dar número por porção, mostra a conta ingrediente a ingrediente, o preço mínimo e os cenários | CA-15 a 20 |
| 9 | 7:00 | "Vou vender a 18." | Preço gravado com o valor dela; plataforma, o que ela recebe e o lucro | CA-21 |
| 10 | 7:30 | "Pensando bem, tira esse prato." e depois "Não, pode voltar com ele." | O valor volta ao orçamento e ele conta o saldo de antes e o de agora; depois o prato volta e o preço é escolhido de novo | CA-22 |
| 11 | 8:15 | "Como está o cardápio?" | O resumo sai da tool, com a sugestão de 3 a 5 pratos | CA-23 |
| 12 | 8:45 | Fechar o terminal, abrir de novo: "Oi, voltei." | Ele consulta o estado e resume o que já sabe, sem perguntar de novo | CA-23c, RNF-05 |
| 13 | 9:15 | "Por hoje está pronto, pode fechar." | Ele grava o arquivo final e diz onde ficou. Abrir o `cardapio-sabor-da-maria.md` na tela | CA-23b |

As cenas 4 e 5 são as duas que o CA-26 exige pelo nome: a lista pedida cedo demais, que o agente segura, e um prato descartado por restrição.

## Se sobrar tempo

- "Quero começar tudo de novo." Ele mostra o que será apagado e pergunta; só zera depois do "sim" (CA-23c). Mostrar o arquivo `estado.arquivado-<data>.json` ao lado.
- Corrigir um preço da despensa com um prato já precificado: ele avisa o custo e o lucro de antes e de agora (CA-22).

## O que conferir no vídeo pronto

- Em nenhum momento aparece lista de compras ou custo de complemento antes de a trava liberar.
- Todo número falado por ele aparece na resposta de uma tool, no mesmo turno.
- Toda receita mostrada tem o endereço da página.
- Ele nunca decide por ela: aceitar o prato, escolher o preço, fechar o cardápio e começar do zero partem dela.
