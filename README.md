# Refactor INSPEQ — MSGAS (API IFS)

Automação em Python para refatoração em lote das **Ações de Manutenção Preventiva (MP / PM Actions)** de inspeção (`RounddefId` iniciado por `PEQ`) no **IFS Applications 10**, utilizando as *projections* OData v4 do IFS Aurena.

---

## Estrutura do Projeto

| Arquivo | Responsabilidade |
| --- | --- |
| `API.py` | Cliente HTTP/OData autenticado para o IFS (`PmActionsHandling.svc` e `PmActionHandling.svc`). |
| `IFS.py` | Regras de negócio da refatoração (`PM`, `atualiza_PM`, `atualiza_operacao`, `remove_OS`, `processar_inspeqs`). |
| `sample.ipynb` | Notebook de execução em paralelo por lotes (`ProcessPoolExecutor`) com acompanhamento de progresso e consolidação de erros/sucessos. |
| `pipeline.md` | Documentação de referência dos endpoints OData e etapas do processo. |

---

## Pré-requisitos e Configuração

- **Python 3.10+**
- Dependências principais:
  - `requests`
  - `beautifulsoup4`
  - `python-dotenv`
  - `ipykernel` / Jupyter (para executar `sample.ipynb`)

Crie um arquivo `.env` na raiz do projeto (ignorado pelo Git) com as credenciais e a URL base das *projections* do IFS:

```env
BASE_API_URL=https://<servidor-ifs>:<porta>/main/ifsapplications/projection/v1
IFS_USERNAME=SEU_USUARIO
IFS_PASSWORD=SUA_SENHA
```

> `BASE_API_URL` deve apontar até `/main/ifsapplications/projection/v1` (sem o nome do `.svc` no final).

---

## Como Funciona o Fluxo

O processamento das MPs segue 4 etapas principais definidas em `IFS.py`:

1. **Listagem das MPs válidas (`PM()`)**
   - Consulta `PmActionsHandling.svc/PmActionSet` com filtro:
     ```text
     startswith(RounddefId, 'PEQ') and Objstate ne IfsApp.PmActionsHandling.PmActionState'Obsolete'
     ```
   - Traz em uma única requisição os campos `PmNo`, `PmRevision`, `MchName`, `Objstate` e `@odata.etag`, eliminando `GET`s redundantes por MP e mantendo o último registro por `PmNo` sem duplicidade.

2. **Atualização do cabeçalho da MP (`atualiza_PM`)**
   - Envia `PATCH` para `PmActionHandling.svc/PmActionSet(PmNo=...,PmRevision='...')` com `If-Match` (ETag), padronizando campos como `OrgCode` (`OCGR`), `WorkTypeId` (`INSP`), `OpStatusId` (`OPE`), `PriorityId` (`2`), `PlanHrs` (`1`), `ValidFrom` (`None`), `PmMerge` (`False`), `DoneBy` e `Signature`.
   - Mescla o retorno do `PATCH` (incluindo o novo `@odata.etag`) e o repassa diretamente para a etapa seguinte.

3. **Atualização da operação e ativação (`atualiza_operacao`)**
   - Busca a operação da revisão em `Reference_PmActionRole` e atualiza via `PATCH` em `PmActionRoleArray`:
     - `Description`: `{MchName} - Preencher medidas do objeto e registrar foto do abrigo/estação`
     - `OrgCode`: `OCGR`
     - `Duration`: `1.0`
   - Caso a MP esteja com `Objstate == "Preliminary"`, altera o status para **Ativo** via `active_PM` (`IfsApp.PmActionHandling.PmAction_Active`).

4. **Cancelamento de OS em `WorkRequest` (`remove_OS`)**
   - Consulta `Reference_PmActionCalendarPlan` filtrando por `PmNo eq {pm_no} and WoStatus eq 'WorkRequest'`.
   - Para cada linha com `WoNo` preenchido, cancela a OS via `PmActionCalendarPlan_CancelWo` (`CancelTaskCause="ERRO_CAD"`, `CancelletionCmnt="Refatoração"`), permitindo gerar novas OS já no novo padrão.

---

## Execução

### 1. Execução em lote paralelo (recomendado — `sample.ipynb`)

Abra `sample.ipynb` e execute as células em ordem:

1. `from IFS import *`
2. `pm = PM()` — carrega todas as MPs elegíveis em `pm.inspeqs`.
3. Célula de processamento paralelo:
   - Ajustáveis no topo da célula:
     - `N_WORKERS = 6`: número de processos paralelos.
     - `TAMANHO_LOTE = 20`: quantidade máxima de MPs por lote.
   - Usa `ProcessPoolExecutor` para que cada worker tenha sua própria instância isolada de `API()` (evitando conflitos de `requests.Session`, cookies e `X-XSRF-TOKEN`).
   - Imprime o progresso a cada lote concluído e, mesmo em caso de erro individual ou interrupção (`KeyboardInterrupt`), consolida ao final:
     - `erros`: lista com `pm_no`, `etapa`, `erro` e `detalhes` da resposta do IFS.
     - `pms_processadas`: todos os `PmNo` dos lotes concluídos.
     - `pms_sucesso`: todos os `PmNo` concluídos sem falha.

### 2. Uso individual via Python

Todas as funções de `IFS.py` aceitam tanto um `dict` retornado por `PM().inspeqs` quanto um `PmNo` (`int`) diretamente:

```python
from IFS import atualiza_PM, atualiza_operacao, remove_OS, processar_inspeqs

# Processar uma lista específica (ex.: reprocessar apenas MPs que falharam)
erros = processar_inspeqs([4793, 4794])

# Ou executar etapas avulsas
pm_atualizada = atualiza_PM(4793)
atualiza_operacao(pm_atualizada)
remove_OS(4793)
```

---

## Métodos Disponíveis em `API.py`

| Método | Verbo | Endpoint (a partir de `BASE_API_URL`) |
| --- | --- | --- |
| `get_PM(params)` | `GET` | `PmActionsHandling.svc/PmActionSet` |
| `create_PM(...)` | `POST` | `PmActionsHandling.svc/PmActionSet` |
| `update_PM(...)` | `PATCH` | `PmActionHandling.svc/PmActionSet(PmNo=...,PmRevision='...')` |
| `active_PM(...)` | `POST` | `PmActionHandling.svc/PmActionSet(PmNo=...,PmRevision='...')/IfsApp.PmActionHandling.PmAction_Active` |
| `get_PM_operation(params)` | `GET` | `PmActionHandling.svc/Reference_PmActionRole` |
| `create_PM_operation(...)` | `POST` | `PmActionHandling.svc/PmActionSet(...)/PmActionRoleArray` |
| `patch_PM_operation(...)` | `PATCH` | `PmActionHandling.svc/PmActionSet(...)/PmActionRoleArray(...)` |
| `get_PM_calendarPlan(params)` | `GET` | `PmActionHandling.svc/Reference_PmActionCalendarPlan` |
| `cancel_PM_calendarPlan_wo(...)` | `POST` | `PmActionHandling.svc/PmActionSet(...)/PmActionCalendarPlanArray(...)/IfsApp.PmActionHandling.PmActionCalendarPlan_CancelWo` |

---

## Detalhes Técnicos do IFS OData Tratados

- **Autenticação e XSRF**: o login é realizado na URL base com envio automático do formulário de callback HTML e captura do cookie `XSRF-TOKEN` no header `X-XSRF-TOKEN` (com reautenticação automática caso a sessão expire).
- **Codificação OData**: parâmetros de query preservam `$` e codificam espaços como `%20` (`__encode_params`), evitando erros `500` no `$filter`.
- **Chaves e Enums na URL**: chaves numéricas (`PmNo`, `RowNo`, `SeqNo`) vão sem aspas; strings (`PmRevision`) vão entre aspas simples; campos de estado (`Objstate`) exigem sintaxe de enum (`IfsApp.PmActionsHandling.PmActionState'Obsolete'`).
- **Controle de concorrência (`If-Match`)**: requisições `PATCH`, `DELETE` e a action `PmAction_Active` enviam o header `If-Match` com o `@odata.etag` do registro (ou `"*"` como fallback).
