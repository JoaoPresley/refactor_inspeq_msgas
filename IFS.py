from API import API

_api = API()
_NAO_OBSOLETA = "Objstate ne IfsApp.PmActionsHandling.PmActionState'Obsolete'"


def _get_pm_valida(pm_no: int) -> dict:
    """Retorna a MP ativa ou preliminar para o PmNo informado."""
    pms = _api.get_PM(params={"$filter": f"PmNo eq {pm_no} and {_NAO_OBSOLETA}"})
    if not pms:
        raise ValueError(f"MP {pm_no} não encontrada (ativa ou preliminar).")
    return pms[-1]


def atualiza_operacao(pm_no: int):
    """Atualiza a operação da ação de MP e ativa caso esteja Preliminar."""
    pm = _get_pm_valida(pm_no)
    pm_rev = pm["PmRevision"].replace("'", "''")
    ops = _api.get_PM_operation(
        params={"$filter": f"PmNo eq {pm_no} and PmRevision eq '{pm_rev}'", "$select": "RowNo"}
    )
    if not ops:
        raise ValueError(f"Nenhuma operação encontrada para MP {pm_no} (revisão {pm['PmRevision']}).")
    pm_op = ops[-1]

    _api.patch_PM_operation(
        etag=pm_op["@odata.etag"],
        pm_no=pm_op["PmNo"],
        row_no=int(pm_op["RowNo"]),
        pm_revision=pm_op["PmRevision"],
        description=f"{pm['MchName']} - Preencher medidas do objeto e registrar foto do abrigo/estação",
        org_code="OCGR",
        duration=1.0,
    )

    if pm["Objstate"] == "Preliminary":
        _api.active_PM(
            etag=pm["@odata.etag"],
            pm_no=pm["PmNo"],
            pm_revision=pm["PmRevision"],
        )


def remove_OS(pm_no: int):
    """Cancela as OS em WorkRequest vinculadas ao plano de calendário da MP."""
    calendar = _api.get_PM_calendarPlan(
        params={"$filter": f"PmNo eq {pm_no} and WoStatus eq 'WorkRequest'"}
    )
    for item in calendar:
        if item.get("WoNo") is not None:
            _api.cancel_PM_calendarPlan_wo(
                pm_no=item["PmNo"],
                pm_revision=item["PmRevision"],
                seq_no=item["SeqNo"],
                wo_no=item["WoNo"],
                cancel_task_cause="ERRO_CAD",
                cancellation_comment="Refatoração",
            )


def atualiza_PM(pm_no: int):
    """Atualiza os dados de cabeçalho da ação de MP."""
    pm = _get_pm_valida(pm_no)
    _api.update_PM(
        etag=pm["@odata.etag"],
        pm_no=pm["PmNo"],
        pm_revision=pm["PmRevision"],
        org_code="OCGR",
        DoneBy="JOAO.VICTOR",
        WorkTypeId="INSP",
        OpStatusId="OPE",
        PriorityId="2",
        PlanHrs=1,
        ValidFrom=None,
        PmMerge=False,
        Signature="JOAO.VICTOR",
    )


def processar_inspeqs(pm_nos: list[int]) -> list[dict]:
    """Processa todas as MPs, registrando exceções sem interromper o lote e retornando os erros."""
    erros: list[dict] = []
    for peq in pm_nos:
        etapa = "inicio"
        try:
            etapa = "atualiza_PM"
            atualiza_PM(peq)
            etapa = "atualiza_operacao"
            atualiza_operacao(peq)
            etapa = "remove_OS"
            remove_OS(peq)
        except Exception as exc:
            detalhes = ""
            if hasattr(exc, "response") and exc.response is not None:
                detalhes = exc.response.text
            registro = {
                "pm_no": peq,
                "etapa": etapa,
                "erro": str(exc),
                "detalhes": detalhes,
            }
            erros.append(registro)
            print(f"[ERRO] MP {peq} ({etapa}): {exc}")

    print(f"Finalizado: {len(pm_nos) - len(erros)}/{len(pm_nos)} MPs sem erro | {len(erros)} erro(s).")
    return erros


class PM:
    def __init__(self):
        # captura os dados do IFS
        json_data = _api.get_PM(
            params={
                "$select": "PmNo",
                "$filter": f"startswith(RounddefId, 'PEQ') and {_NAO_OBSOLETA}",
            }
        )
        # Extrai apenas os PmNo sem duplicidade mantendo a ordem
        self.inspeqs = list(dict.fromkeys(num["PmNo"] for num in json_data))
