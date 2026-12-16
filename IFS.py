from API import API
import numpy as np

_api = API()

def atualiza_operacao(pm_no: int):
    """Atualiza a operação da ação de MP"""
    PM = _api.get_PM(params={"$filter": f"PmNo eq {pm_no}"})[-1]
    PM_op = _api.get_PM_operation(params={"$filter": f"PmNo eq {pm_no}", "$select": "RowNo"})[-1]
    _api.patch_PM_operation(
        #obrigatorios
        etag= PM_op["@odata.etag"],
        pm_no=PM["PmNo"],
        row_no= int(PM_op["RowNo"]),
        pm_revision= PM_op["PmRevision"],
        #opcionais alterados
        description= f"{PM["MchName"]}  - Preencher medidas do objeto e registrar foto do abrigo/estação",
        org_code= "OCGR",
        duration= 1.0
    )

def remove_OS(pm_no: int):
    calendar = _api.get_PM_calendarPlan(
        params= {"$filter": f"PmNo eq {pm_no} and WoStatus eq 'WorkRequest'"}
    )
    _api.cancel_PM_calendarPlan_wo(
        pm_no=calendar["PmNo"],
        pm_revision=calendar["PmRevision"],
        seq_no=calendar["SeqNo"],
        wo_no=calendar["WoNo"],
        cancel_task_cause="ERRO_CAD",
        cancellation_comment="Refatoração"
    )

def atualiza_PM(pm_no: int):
    PM = _api.get_PM(params={"$filter": f"PmNo eq {pm_no}"})[-1]
    _api.update_PM(
    etag= PM["@odata.etag"],
    pm_no=PM["PmNo"],
    pm_revision=PM["PmRevision"],
    org_code= "OCGR",
    DoneBy= "JOAO.VICTOR",
    WorkTypeId= "INSP",
    OpStatusId= "OPE",
    PriorityId= "2",
    PlanHrs= 1,
    ValidFrom= None,
    PmMerge= False,
    Signature= "JOAO.VICTOR"
)

class PM:
    def __init__(self):
        # captura os dados do IFS
        json = _api.get_PM(
            params={
                "$select": "PmNo",
                "$filter": (
                    "startswith(RounddefId, 'PEQ') "
                    "and Objstate ne IfsApp.PmActionsHandling.PmActionState'Obsolete'"
                ),
            }
        )
        # Extrai apenas os PmNo
        self.inspeqs = [num["PmNo"] for num in json]