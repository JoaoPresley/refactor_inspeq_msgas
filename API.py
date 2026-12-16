import os
from urllib.parse import quote, urlencode
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

class API:
    def __init__(self):
        """Inicializa as variaveis de API e carrega as credenciais do .env."""
        load_dotenv()

        self.__url_api = os.getenv("BASE_API_URL")
        self.__USERNAME = os.getenv("IFS_USERNAME")
        self.__PASSWORD = os.getenv("IFS_PASSWORD")

        if not all([self.__url_api, self.__USERNAME, self.__PASSWORD]):
            raise ValueError("Variáveis de ambiente (BASE_API_URL, IFS_USERNAME, IFS_PASSWORD) não foram definidas.")

        self.__url_api = self.__url_api.rstrip("/")

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/154.0.0.0 Safari/537.36"
        })
        self.__authenticated = False

    def __is_base_url_auth_response(self, response: requests.Response) -> bool:
        """Indica que a requisição chegou autenticada ao ODP na URL base (sem .svc)."""
        return response.status_code == 404 or (
            response.status_code == 400 and "ODP_UNSUPPORTED_URL" in response.text
        )

    def __login(self, response: requests.Response, allow_base_url_error: bool = False) -> requests.Response:
        """Realiza o fluxo de login no IFS e retorna a resposta final."""
        login_url = response.url
        try:
            payload = {"username": self.__USERNAME, "password": self.__PASSWORD}
            response_login = self.session.post(login_url, data=payload, allow_redirects=True)
            response_login.raise_for_status()

            if "login?rf=" in response_login.url:
                raise ValueError("Falha de login: usuário ou senha incorretos.")

            soup = BeautifulSoup(response_login.content, "html.parser")
            form = soup.find("form")
            if not form:
                raise ValueError("Falha de rota: form de callback não encontrado.")

            callback_url = form.get("action")
            payload = {
                input_tag.get("name"): input_tag.get("value")
                for input_tag in form.find_all("input") if input_tag.get("name")
            }

            response_callback = self.session.post(callback_url, data=payload, allow_redirects=True)
            if not (allow_base_url_error and self.__is_base_url_auth_response(response_callback)):
                response_callback.raise_for_status()

            xsrf_token = self.session.cookies.get("XSRF-TOKEN")
            if xsrf_token:
                self.session.headers["X-XSRF-TOKEN"] = xsrf_token
            else:
                self.session.headers.pop("X-XSRF-TOKEN", None)

            self.__authenticated = True
            return response_callback

        except requests.exceptions.RequestException as err:
            print(f"Erro na etapa de login: {err}")
            raise

    def __build_url(self, endpoint: str) -> str:
        """Monta a URL completa a partir da base da API de projections do IFS."""
        return f"{self.__url_api}/{endpoint.lstrip('/')}"

    def __encode_params(self, params: dict | str | None) -> str | None:
        """Codifica parâmetros OData preservando '$' e usando '%20' para espaços."""
        if not params:
            return None
        if isinstance(params, dict):
            return urlencode(params, safe="$(),/:'", quote_via=quote)
        return params

    def __ensure_authenticated(self) -> None:
        """Garante que a sessão esteja autenticada usando a URL base padrão."""
        if self.__authenticated:
            return
        response = self.session.get(self.__url_api, allow_redirects=True)
        content_type = response.headers.get("Content-Type", "").lower()
        if "login" in response.url.lower() or (
            response.ok and "text/html" in content_type and "<form" in response.text.lower()
        ):
            self.__login(response, allow_base_url_error=True)
        elif not self.__is_base_url_auth_response(response):
            response.raise_for_status()
        self.__authenticated = True

    def __get(self, endpoint: str, params: dict | str | None = None) -> dict:
        """Executa uma requisição GET autenticada no IFS e retorna o JSON."""
        url = self.__build_url(endpoint)
        encoded_params = self.__encode_params(params)
        try:
            self.__ensure_authenticated()

            response = self.session.get(url, params=encoded_params, allow_redirects=True)

            content_type = response.headers.get("Content-Type", "").lower()
            if "login" in response.url.lower() or (
                response.ok and "application/json" not in content_type
            ):
                self.__authenticated = False
                self.__ensure_authenticated()
                response = self.session.get(url, params=encoded_params, allow_redirects=True)

            response.raise_for_status()
            return response.json()

        except requests.exceptions.HTTPError as err:
            details = err.response.text if err.response is not None else ""
            print(f"Erro ao consultar {url}: {err}\nDetalhes da resposta: {details}")
            raise
        except requests.exceptions.RequestException as err:
            print(f"Erro ao consultar {url}: {err}")
            raise

    def __post(self, endpoint: str, payload: dict, etag: str | None = None) -> dict:
        """Executa uma requisição POST autenticada no IFS e retorna o JSON."""
        url = self.__build_url(endpoint)
        try:
            self.__ensure_authenticated()

            headers = {"Accept": "application/json"}
            if etag is not None:
                headers["If-Match"] = etag or "*"
            response = self.session.post(url, json=payload, headers=headers, allow_redirects=True)

            content_type = response.headers.get("Content-Type", "").lower()
            if "login" in response.url.lower() or (
                response.ok and response.content and "application/json" not in content_type
            ):
                self.__authenticated = False
                self.__ensure_authenticated()
                response = self.session.post(url, json=payload, headers=headers, allow_redirects=True)

            response.raise_for_status()
            return response.json() if response.content else {}

        except requests.exceptions.HTTPError as err:
            details = err.response.text if err.response is not None else ""
            print(f"Erro ao enviar POST para {url}: {err}\nDetalhes da resposta: {details}")
            raise
        except requests.exceptions.RequestException as err:
            print(f"Erro ao enviar POST para {url}: {err}")
            raise

    def __patch(self, endpoint: str, payload: dict, etag: str = "*") -> dict:
        """Executa uma requisição PATCH autenticada no IFS e retorna o JSON."""
        url = self.__build_url(endpoint)
        try:
            self.__ensure_authenticated()

            headers = {
                "Accept": "application/json",
                "If-Match": etag or "*",
            }
            response = self.session.patch(url, json=payload, headers=headers, allow_redirects=True)

            content_type = response.headers.get("Content-Type", "").lower()
            if "login" in response.url.lower() or (
                response.ok and response.content and "application/json" not in content_type
            ):
                self.__authenticated = False
                self.__ensure_authenticated()
                response = self.session.patch(url, json=payload, headers=headers, allow_redirects=True)

            response.raise_for_status()
            return response.json() if response.content else {}

        except requests.exceptions.HTTPError as err:
            details = err.response.text if err.response is not None else ""
            print(f"Erro ao enviar PATCH para {url}: {err}\nDetalhes da resposta: {details}")
            raise
        except requests.exceptions.RequestException as err:
            print(f"Erro ao enviar PATCH para {url}: {err}")
            raise

    def __delete(self, endpoint: str, etag: str = "*") -> dict:
        """Executa uma requisição DELETE autenticada no IFS e retorna o JSON (ou dict vazio em 204)."""
        url = self.__build_url(endpoint)
        try:
            self.__ensure_authenticated()

            headers = {
                "Accept": "application/json",
                "If-Match": etag or "*",
            }
            response = self.session.delete(url, headers=headers, allow_redirects=True)

            content_type = response.headers.get("Content-Type", "").lower()
            if "login" in response.url.lower() or (
                response.ok and response.content and "application/json" not in content_type
            ):
                self.__authenticated = False
                self.__ensure_authenticated()
                response = self.session.delete(url, headers=headers, allow_redirects=True)

            response.raise_for_status()
            return response.json() if response.content else {}

        except requests.exceptions.HTTPError as err:
            details = err.response.text if err.response is not None else ""
            print(f"Erro ao enviar DELETE para {url}: {err}\nDetalhes da resposta: {details}")
            raise
        except requests.exceptions.RequestException as err:
            print(f"Erro ao enviar DELETE para {url}: {err}")
            raise

    def get_PM(self, params: dict | str | None = None) -> list[dict]:
        """Obtém a lista de PM actions via PmActionsHandling.svc/PmActionSet."""
        data = self.__get("PmActionsHandling.svc/PmActionSet", params=params)
        return data.get("value", [])

    def create_PM(
        self,
        pm_revision: str,
        mch_code_contract: str,
        mch_code: str,
        signature: str,
        org_contract: str,
        org_code: str,
        pm_performed_date_based: str = "No",
        revision_control: bool = True,
        connection_type: str = "Equipment",
        sched_maint_win: bool = True,
        pm_merge: bool = False,
        **extra_fields,
    ) -> dict:
        """Cria uma nova entidade de PM Action via POST em PmActionsHandling.svc/PmActionSet."""
        payload = {
            "PmRevision": pm_revision,
            "MchCodeContract": mch_code_contract,
            "MchCode": mch_code,
            "Signature": signature,
            "OrgContract": org_contract,
            "OrgCode": org_code,
            "PmPerformedDateBased": pm_performed_date_based,
            "RevisionControl": revision_control,
            "ConnectionType": connection_type,
            "SchedMaintWin": sched_maint_win,
            "PmMerge": pm_merge,
            **extra_fields,
        }

        required_text_fields = ("PmRevision", "MchCode", "Signature", "OrgContract", "OrgCode")
        missing = [field for field in required_text_fields if not payload.get(field)]
        if missing:
            raise ValueError(f"Campos obrigatórios ausentes ou vazios: {', '.join(missing)}")

        return self.__post("PmActionsHandling.svc/PmActionSet", payload=payload)

    def update_PM(
        self,
        pm_no: int,
        pm_revision: str,
        etag: str = "*",
        mch_code_contract: str | None = None,
        mch_code: str | None = None,
        signature: str | None = None,
        org_contract: str | None = None,
        org_code: str | None = None,
        pm_performed_date_based: str | None = None,
        revision_control: bool | None = None,
        connection_type: str | None = None,
        sched_maint_win: bool | None = None,
        pm_merge: bool | None = None,
        **extra_fields,
    ) -> dict:
        """Atualiza uma ação de MP via PATCH em PmActionHandling.svc/PmActionSet(PmNo=...,PmRevision='...')."""
        if pm_no is None or not pm_revision:
            missing = [
                name
                for name, value in (
                    ("PmNo", pm_no is not None),
                    ("PmRevision", bool(pm_revision)),
                )
                if not value
            ]
            raise ValueError(f"Chaves obrigatórias ausentes ou vazias: {', '.join(missing)}")

        optional_fields = {
            "MchCodeContract": mch_code_contract,
            "MchCode": mch_code,
            "Signature": signature,
            "OrgContract": org_contract,
            "OrgCode": org_code,
            "PmPerformedDateBased": pm_performed_date_based,
            "RevisionControl": revision_control,
            "ConnectionType": connection_type,
            "SchedMaintWin": sched_maint_win,
            "PmMerge": pm_merge,
        }
        payload: dict = {key: value for key, value in optional_fields.items() if value is not None}
        payload.update(extra_fields)

        if not payload:
            raise ValueError("Informe ao menos um campo para atualizar na ação de MP.")

        pm_revision_escaped = pm_revision.replace("'", "''")
        endpoint = f"PmActionHandling.svc/PmActionSet(PmNo={pm_no},PmRevision='{pm_revision_escaped}')"
        return self.__patch(endpoint, payload=payload, etag=etag)

    def active_PM(
        self,
        pm_no: int,
        pm_revision: str,
        etag: str = "*",
    ) -> dict:
        """Altera o status de uma ação de MP para Ativo via IfsApp.PmActionHandling.PmAction_Active."""
        if pm_no is None or not pm_revision:
            missing = [
                name
                for name, value in (
                    ("PmNo", pm_no is not None),
                    ("PmRevision", bool(pm_revision)),
                )
                if not value
            ]
            raise ValueError(f"Chaves obrigatórias ausentes ou vazias: {', '.join(missing)}")

        pm_revision_escaped = pm_revision.replace("'", "''")
        endpoint = (
            f"PmActionHandling.svc/PmActionSet(PmNo={pm_no},PmRevision='{pm_revision_escaped}')"
            "/IfsApp.PmActionHandling.PmAction_Active"
        )
        return self.__post(endpoint, payload={}, etag=etag)

    def get_PM_operation(self, params: dict | str | None = None) -> list[dict]:
        """Obtém a lista de operações de MP via PmActionHandling.svc/Reference_PmActionRole."""
        data = self.__get("PmActionHandling.svc/Reference_PmActionRole", params=params)
        return data.get("value", [])

    def create_PM_operation(
        self,
        pm_no: int,
        pm_revision: str,
        description: str,
        org_contract: str | None = None,
        org_code: str | None = None,
        duration: float | None = None,
        row_no: int | None = None,
        remark: str | None = None,
        **extra_fields,
    ) -> dict:
        """Cria uma nova operação de MP via POST em PmActionHandling.svc/PmActionSet(...)/PmActionRoleArray."""
        if pm_no is None or not pm_revision or not description:
            missing = [
                name
                for name, value in (
                    ("PmNo", pm_no is not None),
                    ("PmRevision", bool(pm_revision)),
                    ("Description", bool(description)),
                )
                if not value
            ]
            raise ValueError(f"Campos obrigatórios ausentes ou vazios: {', '.join(missing)}")

        payload: dict = {
            "PmNo": pm_no,
            "PmRevision": pm_revision,
            "Description": description,
        }

        optional_fields = {
            "OrgContract": org_contract,
            "OrgCode": org_code,
            "Duration": duration,
            "RowNo": row_no,
            "Remark": remark,
        }
        payload.update({key: value for key, value in optional_fields.items() if value is not None})
        payload.update(extra_fields)

        pm_revision_escaped = pm_revision.replace("'", "''")
        endpoint = f"PmActionHandling.svc/PmActionSet(PmNo={pm_no},PmRevision='{pm_revision_escaped}')/PmActionRoleArray"
        return self.__post(endpoint, payload=payload)

    def patch_PM_operation(
        self,
        pm_no: int,
        pm_revision: str,
        row_no: int,
        description: str | None = None,
        org_contract: str | None = None,
        org_code: str | None = None,
        duration: float | None = None,
        remark: str | None = None,
        etag: str = "*",
        **extra_fields,
    ) -> dict:
        """Atualiza uma operação de MP via PATCH em PmActionHandling.svc/PmActionSet(...)/PmActionRoleArray(...)."""
        if pm_no is None or not pm_revision or row_no is None:
            missing = [
                name
                for name, value in (
                    ("PmNo", pm_no is not None),
                    ("PmRevision", bool(pm_revision)),
                    ("RowNo", row_no is not None),
                    ("Etag", etag is not None),
                )
                if not value
            ]
            raise ValueError(f"Chaves obrigatórias ausentes ou vazias: {', '.join(missing)}")

        optional_fields = {
            "Description": description,
            "OrgContract": org_contract,
            "OrgCode": org_code,
            "Duration": duration,
            "Remark": remark,
        }
        payload: dict = {key: value for key, value in optional_fields.items() if value is not None}
        payload.update(extra_fields)

        if not payload:
            raise ValueError("Informe ao menos um campo para atualizar na operação de MP.")

        pm_revision_escaped = pm_revision.replace("'", "''")
        endpoint = (
            f"PmActionHandling.svc/PmActionSet(PmNo={pm_no},PmRevision='{pm_revision_escaped}')"
            f"/PmActionRoleArray(PmNo={pm_no},PmRevision='{pm_revision_escaped}',RowNo={row_no})"
        )
        return self.__patch(endpoint, payload=payload, etag=etag)

    def get_PM_calendarPlan(self, params: dict | str | None = None) -> list[dict]:
        """Obtém os dados do plano de calendário das MPs via PmActionHandling.svc/Reference_PmActionCalendarPlan."""
        data = self.__get("PmActionHandling.svc/Reference_PmActionCalendarPlan", params=params)
        return data.get("value", [])

    def cancel_PM_calendarPlan_wo(
        self,
        pm_no: int,
        pm_revision: str,
        seq_no: int,
        wo_no: int,
        cancel_task_cause: str,
        cancellation_comment: str | None = None,
    ) -> dict:
        """Cancela a OS (WoNo) vinculada a uma linha do calendário via PmActionCalendarPlan_CancelWo."""
        if (
            pm_no is None
            or not pm_revision
            or seq_no is None
            or wo_no is None
            or not cancel_task_cause
        ):
            missing = [
                name
                for name, value in (
                    ("PmNo", pm_no is not None),
                    ("PmRevision", bool(pm_revision)),
                    ("SeqNo", seq_no is not None),
                    ("WoNo", wo_no is not None),
                    ("CancelTaskCause", bool(cancel_task_cause)),
                )
                if not value
            ]
            raise ValueError(f"Campos obrigatórios ausentes ou vazios: {', '.join(missing)}")

        payload = {
            "WoNo": wo_no,
            "CancelTaskCause": cancel_task_cause,
            "CancelletionCmnt": cancellation_comment,
        }

        pm_revision_escaped = pm_revision.replace("'", "''")
        endpoint = (
            f"PmActionHandling.svc/PmActionSet(PmNo={pm_no},PmRevision='{pm_revision_escaped}')"
            f"/PmActionCalendarPlanArray(PmNo={pm_no},PmRevision='{pm_revision_escaped}',SeqNo={seq_no})"
            "/IfsApp.PmActionHandling.PmActionCalendarPlan_CancelWo"
        )
        return self.__post(endpoint, payload=payload)
