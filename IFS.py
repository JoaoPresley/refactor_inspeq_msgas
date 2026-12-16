from API import API

_api = API()
_NAO_OBSOLETA = "Objstate ne IfsApp.PmActionsHandling.PmActionState'Obsolete'"


def _get_pm_valida(pm_no: int) -> dict:
    """Retorna a MP ativa ou preliminar para o PmNo informado."""
    pms = _api.get_PM(params={"$filter": f"PmNo eq {pm_no} and {_NAO_OBSOLETA}"})
    if not pms:
        raise ValueError(f"MP {pm_no} não encontrada (ativa ou preliminar).")
    return pms[-1]


def _resolver_pm(pm: int | dict) -> dict:
    """Usa o dict já carregado da MP ou consulta na API caso receba apenas o PmNo."""
    return pm if isinstance(pm, dict) else _get_pm_valida(pm)


def atualiza_operacao(pm: int | dict):
    """Atualiza a operação da ação de MP e ativa caso esteja Preliminar."""
    pm_data = _resolver_pm(pm)
    pm_no = pm_data["PmNo"]
    pm_rev = pm_data["PmRevision"].replace("'", "''")
    ops = _api.get_PM_operation(
        params={"$filter": f"PmNo eq {pm_no} and PmRevision eq '{pm_rev}'", "$select": "RowNo"}
    )
    if not ops:
        raise ValueError(f"Nenhuma operação encontrada para MP {pm_no} (revisão {pm_data['PmRevision']}).")
    pm_op = ops[-1]

    _api.patch_PM_operation(
        etag=pm_op["@odata.etag"],
        pm_no=pm_op["PmNo"],
        row_no=int(pm_op["RowNo"]),
        pm_revision=pm_op["PmRevision"],
        description=f"{pm_data['MchName']} - Preencher medidas do objeto e registrar foto do abrigo/estação",
        org_code="OCGR",
        duration=1.0,
    )

    if pm_data["Objstate"] == "Preliminary":
        _api.active_PM(
            etag=pm_data.get("@odata.etag", "*"),
            pm_no=pm_data["PmNo"],
            pm_revision=pm_data["PmRevision"],
        )


def remove_OS(pm: int | dict):
    """Cancela as OS em WorkRequest vinculadas ao plano de calendário da MP."""
    pm_no = pm["PmNo"] if isinstance(pm, dict) else pm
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


def atualiza_PM(pm: int | dict) -> dict:
    """Atualiza os dados de cabeçalho da ação de MP e retorna os dados atualizados."""
    pm_data = _resolver_pm(pm)
    atualizada = (
        _api.update_PM(
            etag=pm_data["@odata.etag"],
            pm_no=pm_data["PmNo"],
            pm_revision=pm_data["PmRevision"],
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
        or {}
    )
    resultado = {**pm_data, **atualizada}
    if "@odata.etag" not in atualizada:
        resultado["@odata.etag"] = "*"
    return resultado


def processar_inspeqs(pm_items: list[int | dict]) -> list[dict]:
    """Processa todas as MPs, registrando exceções sem interromper o lote e retornando os erros."""
    erros: list[dict] = []
    for item in pm_items:
        pm_no = item["PmNo"] if isinstance(item, dict) else item
        print(f"Procesando: {pm_no}")
        etapa = "inicio"
        try:
            etapa = "atualiza_PM"
            pm_atualizada = atualiza_PM(item)
            etapa = "atualiza_operacao"
            atualiza_operacao(pm_atualizada)
            etapa = "remove_OS"
            remove_OS(pm_no)
        except Exception as exc:
            detalhes = ""
            if hasattr(exc, "response") and exc.response is not None:
                detalhes = exc.response.text
            registro = {
                "pm_no": pm_no,
                "etapa": etapa,
                "erro": str(exc),
                "detalhes": detalhes,
            }
            erros.append(registro)
            print(f"[ERRO] MP {pm_no} ({etapa}): {exc}")

    print(f"Finalizado: {len(pm_items) - len(erros)}/{len(pm_items)} MPs sem erro | {len(erros)} erro(s).")
    return erros


class PM:
    def __init__(self):
        # Captura os campos já necessários para evitar GETs redundantes por MP
        json_data = _api.get_PM(
            params={
                "$select": "PmNo,PmRevision,MchName,Objstate",
                "$filter": f"startswith(RounddefId, 'PEQ') and {_NAO_OBSOLETA}",
            }
        )
        # Mantém o último registro por PmNo sem duplicidade (mesma regra de _get_pm_valida)
        por_pm_no = {item["PmNo"]: item for item in json_data}
        self.inspeqs = list(por_pm_no.values())
