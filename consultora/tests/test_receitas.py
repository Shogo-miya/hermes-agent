"""Contratos das receitas candidatas: fonte obrigatória, aceite, rejeição com motivo (CA-04, CA-06, RNF-03)."""

import pytest

from cardapio.erros import EntradaInvalida
from cardapio.receitas import Situacao, avaliar_candidata, descrever_candidata, o_que_evitar, registrar_candidatas

URL_FEIJOADA = "https://www.receitas.example/feijoada-simples"
URL_ESCONDIDINHO = "https://cozinha.example/escondidinho-de-carne"


def _c(nome="Feijoada simples", url=URL_FEIJOADA, **outros):
    return {"nome": nome, "url": url, **outros}


def _registrar(candidatas, *entradas):
    return registrar_candidatas(candidatas, list(entradas))


def _com_duas():
    return _registrar((), _c(rendimento_porcoes=6), _c("Escondidinho de carne", URL_ESCONDIDINHO, rendimento_porcoes=4))[0]


# --- registrar: toda candidata tem fonte (CA-04) ------------------------------------------


def test_candidata_registrada_guarda_nome_url_e_rendimento_e_fica_sem_resposta():
    candidatas, registradas = _registrar((), _c(rendimento_porcoes=6))

    assert candidatas == registradas
    (feijoada,) = candidatas
    assert (feijoada.nome, feijoada.url, feijoada.rendimento_porcoes) == ("Feijoada simples", URL_FEIJOADA, 6)
    assert feijoada.situacao is Situacao.APRESENTADA
    assert feijoada.motivo_da_rejeicao is None


@pytest.mark.parametrize(
    "url",
    [None, "", "   ", "feijoada simples", "www.receitas.example/feijoada", "ftp://receitas.example/feijoada", "https://"],
    ids=["ausente", "vazia", "so_espaco", "texto", "sem_http", "outro_protocolo", "sem_site"],
)
def test_candidata_sem_endereco_da_pagina_e_recusada(url):
    with pytest.raises(EntradaInvalida, match="endereço"):
        _registrar((), _c(url=url))


def test_candidata_sem_o_campo_url_e_recusada():
    with pytest.raises(EntradaInvalida, match="endereço"):
        _registrar((), {"nome": "Feijoada simples"})


def test_rendimento_que_a_pagina_nao_informa_fica_vazio_e_nao_e_inventado():
    candidatas, _ = _registrar((), _c())

    assert candidatas[0].rendimento_porcoes is None


def test_rendimento_escrito_como_texto_de_numero_e_aceito():
    candidatas, _ = _registrar((), _c(rendimento_porcoes="6"))

    assert candidatas[0].rendimento_porcoes == 6


@pytest.mark.parametrize("rendimento", [0, -2, "seis", "6 porções", 2.5, True], ids=str)
def test_rendimento_que_nao_e_numero_inteiro_de_porcoes_e_recusado(rendimento):
    with pytest.raises(EntradaInvalida, match="porções"):
        _registrar((), _c(rendimento_porcoes=rendimento))


@pytest.mark.parametrize("nome", [None, "", "  ", "x" * 121], ids=["ausente", "vazio", "so_espaco", "longo"])
def test_nome_ausente_ou_longo_demais_e_recusado(nome):
    with pytest.raises(EntradaInvalida, match="nome"):
        _registrar((), _c(nome=nome))


def test_campo_desconhecido_e_recusado_para_custo_nao_entrar_pela_candidata():
    """CA-05: nesta etapa não há custo de complemento nem lista de compras."""
    with pytest.raises(EntradaInvalida, match="custo_dos_complementos"):
        _registrar((), _c(custo_dos_complementos="12,00"))


@pytest.mark.parametrize("entradas", [None, "feijoada", {}, []], ids=["nada", "texto", "objeto", "lista_vazia"])
def test_chamada_sem_lista_de_candidatas_e_recusada(entradas):
    with pytest.raises(EntradaInvalida):
        registrar_candidatas((), entradas)


def test_entrada_que_nao_e_objeto_e_recusada():
    with pytest.raises(EntradaInvalida, match="candidata 1"):
        registrar_candidatas((), ["feijoada"])


def test_uma_entrada_invalida_recusa_o_lote_inteiro():
    with pytest.raises(EntradaInvalida, match="candidata 2"):
        _registrar((), _c(), _c("Escondidinho", url=""))


def test_a_mesma_pagina_duas_vezes_na_chamada_e_recusada():
    with pytest.raises(EntradaInvalida, match="mais de uma vez"):
        _registrar((), _c(), _c("Feijoada da vovó", URL_FEIJOADA + "/"))


def test_registrar_nao_altera_a_lista_de_origem():
    origem = _com_duas()

    _registrar(origem, _c("Arroz de carreteiro", "https://receitas.example/carreteiro"))

    assert len(origem) == 2


# --- a mesma página, escrita de outro jeito ----------------------------------------------


@pytest.mark.parametrize(
    "outra_forma",
    [
        "http://receitas.example/feijoada-simples",
        "https://WWW.Receitas.Example/feijoada-simples/",
        "https://www.receitas.example/feijoada-simples#modo-de-preparo",
        "https://www.receitas.example/feijoada-simples?utm_source=busca&utm_medium=x",
    ],
    ids=["sem_www_e_http", "maiusculas_e_barra", "ancora", "rastreio"],
)
def test_a_mesma_pagina_registrada_de_novo_atualiza_e_nao_duplica(outra_forma):
    candidatas, registradas = _registrar(_com_duas(), _c("Feijoada simples", outra_forma, rendimento_porcoes=8))

    assert [c.nome for c in candidatas] == ["Feijoada simples", "Escondidinho de carne"]
    assert candidatas[0].rendimento_porcoes == 8
    assert candidatas[0].url == URL_FEIJOADA
    assert registradas == (candidatas[0],)


def test_pagina_com_outro_parametro_na_url_e_outra_receita():
    candidatas, _ = _registrar(
        (), _c("Feijoada", "https://receitas.example/receita?id=10"), _c("Escondidinho", "https://receitas.example/receita?id=11"),
    )

    assert len(candidatas) == 2


def test_registrar_de_novo_nao_apaga_o_aceite_dela():
    aceitas, _ = avaliar_candidata(_com_duas(), "Feijoada simples", "aceita")

    candidatas, _ = _registrar(aceitas, _c(rendimento_porcoes=8))

    assert candidatas[0].situacao is Situacao.ACEITA


# --- aceite e rejeição (CA-06) -----------------------------------------------------------


def test_rejeicao_guarda_o_motivo_e_devolve_a_situacao_anterior():
    candidatas, avaliacao = avaliar_candidata(_com_duas(), "Feijoada simples", "rejeitada", "dá trabalho demais")

    assert candidatas[0].situacao is Situacao.REJEITADA
    assert candidatas[0].motivo_da_rejeicao == "dá trabalho demais"
    assert avaliacao.candidata == candidatas[0]
    assert avaliacao.anterior is Situacao.APRESENTADA
    assert candidatas[1].situacao is Situacao.APRESENTADA


@pytest.mark.parametrize("motivo", [None, "", "   "], ids=["ausente", "vazio", "so_espaco"])
def test_rejeicao_sem_motivo_e_recusada(motivo):
    with pytest.raises(EntradaInvalida, match="motivo"):
        avaliar_candidata(_com_duas(), "Feijoada simples", "rejeitada", motivo)


def test_motivo_longo_demais_e_recusado():
    with pytest.raises(EntradaInvalida, match="motivo"):
        avaliar_candidata(_com_duas(), "Feijoada simples", "rejeitada", "x" * 301)


def test_aceite_nao_guarda_motivo():
    candidatas, avaliacao = avaliar_candidata(_com_duas(), "Feijoada simples", "aceita", "ela adora fazer")

    assert candidatas[0].situacao is Situacao.ACEITA
    assert candidatas[0].motivo_da_rejeicao is None
    assert avaliacao.anterior is Situacao.APRESENTADA


def test_ela_volta_atras_da_rejeicao_e_o_motivo_sai():
    rejeitadas, _ = avaliar_candidata(_com_duas(), "Feijoada simples", "rejeitada", "dá trabalho demais")

    candidatas, avaliacao = avaliar_candidata(rejeitadas, "Feijoada simples", "apresentada")

    assert candidatas[0].situacao is Situacao.APRESENTADA
    assert candidatas[0].motivo_da_rejeicao is None
    assert avaliacao.anterior is Situacao.REJEITADA


def test_ela_muda_de_ideia_sobre_uma_receita_aceita():
    aceitas, _ = avaliar_candidata(_com_duas(), "Feijoada simples", "aceita")

    candidatas, avaliacao = avaliar_candidata(aceitas, "Feijoada simples", "rejeitada", "enjoou de feijoada")

    assert candidatas[0].situacao is Situacao.REJEITADA
    assert avaliacao.anterior is Situacao.ACEITA


@pytest.mark.parametrize("decisao", [None, "", "talvez", "aceito", "descartada"], ids=str)
def test_decisao_desconhecida_e_recusada(decisao):
    with pytest.raises(EntradaInvalida, match="aceita, rejeitada, apresentada"):
        avaliar_candidata(_com_duas(), "Feijoada simples", decisao, "motivo")


def test_avaliar_nao_altera_a_lista_de_origem():
    origem = _com_duas()

    avaliar_candidata(origem, "Feijoada simples", "rejeitada", "dá trabalho demais")

    assert origem[0].situacao is Situacao.APRESENTADA


# --- qual receita ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "receita",
    ["feijoada simples", "  FEIJOADA   SIMPLES ", URL_FEIJOADA, "http://receitas.example/feijoada-simples/"],
    ids=["minusculas", "maiusculas_e_espaco", "url", "url_de_outro_jeito"],
)
def test_a_receita_e_achada_pelo_nome_ou_pelo_endereco(receita):
    candidatas, _ = avaliar_candidata(_com_duas(), receita, "aceita")

    assert [c.situacao for c in candidatas] == [Situacao.ACEITA, Situacao.APRESENTADA]


def test_nome_sem_acento_acha_a_receita_com_acento():
    candidatas, _ = _registrar((), _c("Macarrão à bolonhesa", "https://receitas.example/bolonhesa"))

    candidatas, _ = avaliar_candidata(candidatas, "macarrao a bolonhesa", "aceita")

    assert candidatas[0].situacao is Situacao.ACEITA


def test_receita_que_nao_foi_registrada_e_recusada_com_as_que_existem():
    with pytest.raises(EntradaInvalida, match="Feijoada simples.*Escondidinho de carne"):
        avaliar_candidata(_com_duas(), "Lasanha", "aceita")


@pytest.mark.parametrize("receita", [None, "", "  "], ids=["ausente", "vazia", "so_espaco"])
def test_avaliar_sem_dizer_a_receita_e_recusado(receita):
    with pytest.raises(EntradaInvalida, match="receita"):
        avaliar_candidata(_com_duas(), receita, "aceita")


def test_avaliar_sem_nenhuma_candidata_registrada_diz_o_que_fazer():
    with pytest.raises(EntradaInvalida, match="registrar_candidatas"):
        avaliar_candidata((), "Feijoada simples", "aceita")


def test_duas_receitas_com_o_mesmo_nome_pedem_o_endereco():
    candidatas, _ = _registrar(_com_duas(), _c("Feijoada simples", "https://outro.example/feijoada"))

    with pytest.raises(EntradaInvalida, match="endereço"):
        avaliar_candidata(candidatas, "Feijoada simples", "aceita")

    candidatas, _ = avaliar_candidata(candidatas, "https://outro.example/feijoada", "aceita")
    assert [c.situacao for c in candidatas] == [Situacao.APRESENTADA, Situacao.APRESENTADA, Situacao.ACEITA]


# --- receita rejeitada não volta (CA-06) -------------------------------------------------


def _com_feijoada_rejeitada():
    return avaliar_candidata(_com_duas(), "Feijoada simples", "rejeitada", "dá trabalho demais")[0]


def test_pagina_rejeitada_nao_e_registrada_de_novo_e_a_recusa_diz_o_motivo():
    with pytest.raises(EntradaInvalida, match="dá trabalho demais"):
        _registrar(_com_feijoada_rejeitada(), _c("Feijoada rápida", "http://receitas.example/feijoada-simples?utm_source=x"))


def test_receita_rejeitada_nao_volta_com_o_mesmo_nome_vinda_de_outra_pagina():
    with pytest.raises(EntradaInvalida, match="dá trabalho demais"):
        _registrar(_com_feijoada_rejeitada(), _c("feijoada SIMPLES", "https://outro.example/feijoada"))


def test_pagina_rejeitada_nao_volta_com_o_acento_do_endereco_escrito_em_codigo():
    com_acento = "https://blog.example/post/espaguete-com-carne-moída-receita"
    candidatas, _ = _registrar((), _c("Espaguete com carne moída", com_acento))
    rejeitada, _ = avaliar_candidata(candidatas, com_acento, "rejeitada", "dá trabalho demais")

    with pytest.raises(EntradaInvalida, match="dá trabalho demais"):
        _registrar(rejeitada, _c("Macarrão da casa", "https://blog.example/post/espaguete-com-carne-mo%C3%ADda-receita"))


def test_pagina_rejeitada_no_meio_do_lote_recusa_as_outras():
    with pytest.raises(EntradaInvalida, match="rejeitou"):
        _registrar(_com_feijoada_rejeitada(), _c("Arroz de carreteiro", "https://receitas.example/carreteiro"), _c())


def test_outra_receita_continua_podendo_ser_registrada_depois_de_uma_rejeicao():
    candidatas, _ = _registrar(_com_feijoada_rejeitada(), _c("Arroz de carreteiro", "https://receitas.example/carreteiro"))

    assert [c.situacao for c in candidatas] == [Situacao.REJEITADA, Situacao.APRESENTADA, Situacao.APRESENTADA]


def test_depois_que_ela_volta_atras_a_receita_pode_ser_registrada_de_novo():
    liberadas, _ = avaliar_candidata(_com_feijoada_rejeitada(), "Feijoada simples", "apresentada")

    candidatas, _ = _registrar(liberadas, _c(rendimento_porcoes=10))

    assert candidatas[0].rendimento_porcoes == 10


# --- o que a tool mostra -----------------------------------------------------------------


def test_descricao_da_candidata_traz_fonte_rendimento_situacao_e_motivo():
    candidatas = _com_feijoada_rejeitada()

    assert descrever_candidata(candidatas[0]) == {
        "nome": "Feijoada simples",
        "url": URL_FEIJOADA,
        "rendimento_porcoes": 6,
        "situacao": "rejeitada",
        "motivo_da_rejeicao": "dá trabalho demais",
    }


def test_o_que_evitar_junta_as_rejeicoes_e_o_que_a_cozinha_nao_tem():
    """CA-06 e CA-10: o motivo da rejeição e o que ela não tem orientam as próximas buscas."""
    from cardapio.cozinha import Cozinha, registrar_respostas

    cozinha, _ = registrar_respostas(Cozinha(), [
        {"grupo": "utensilios", "item": "forno", "resposta": "nao_tem"},
        {"grupo": "utensilios", "item": "fogão de 4 bocas", "resposta": "tem"},
        {"grupo": "tecnicas", "item": "massa folhada", "resposta": "nao_tem"},
    ])

    assert o_que_evitar(_com_feijoada_rejeitada(), cozinha) == {
        "rejeitadas": [{"nome": "Feijoada simples", "motivo": "dá trabalho demais"}],
        "nao_tem_na_cozinha": ["forno", "massa folhada"],
    }


def test_sem_rejeicao_nem_resposta_da_cozinha_nao_ha_o_que_evitar():
    from cardapio.cozinha import Cozinha

    assert o_que_evitar(_com_duas(), Cozinha()) == {"rejeitadas": [], "nao_tem_na_cozinha": []}
