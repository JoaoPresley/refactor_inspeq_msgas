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

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/154.0.0.0 Safari/537.36"
        })
    def __login(self, response: requests.Response) -> requests.Response:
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
            response_callback.raise_for_status()
            return response_callback

        except requests.exceptions.RequestException as err:
            print(f"Erro na etapa de login: {err}")
            raise

    def __build_url(self, endpoint: str) -> str:
        """Monta a URL completa a partir da base da API de projections do IFS."""
        base_url = self.__url_api.rstrip("/")
        if "/projection/v1" in base_url:
            base_url = base_url.split("/projection/v1")[0] + "/projection/v1"
        return f"{base_url}/{endpoint.lstrip('/')}"

    def __encode_params(self, params: dict | str | None) -> str | None:
        """Codifica parâmetros OData preservando '$' e usando '%20' para espaços."""
        if not params:
            return None
        if isinstance(params, dict):
            return urlencode(params, safe="$(),/:'", quote_via=quote)
        return params

    def __get(self, endpoint: str, params: dict | str | None = None) -> dict:
        """Executa uma requisição GET autenticada no IFS e retorna o JSON."""
        url = self.__build_url(endpoint)
        encoded_params = self.__encode_params(params)
        try:
            response = self.session.get(url, params=encoded_params, allow_redirects=True)
            response.raise_for_status()

            content_type = response.headers.get("Content-Type", "").lower()
            if "login" in response.url.lower() or "application/json" not in content_type:
                response = self.__login(response)
                if "application/json" not in response.headers.get("Content-Type", "").lower():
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

    def get_PM(self, params: dict | str | None = None) -> list[dict]:
        """Obtém a lista de PM actions via PmActionsHandling.svc/PmActionSet."""
        data = self.__get("PmActionsHandling.svc/PmActionSet", params=params)
        return data.get("value", [])
