"""Model transport shared by both agents. Secrets come from the server environment."""
import json
import os
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request


class ModelError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def model_status():
    model = os.getenv("MEDBRIEF_MODEL", "").strip()
    provider = os.getenv("MEDBRIEF_PROVIDER", "ollama" if model else "rules")
    if provider not in {"rules", "ollama", "compatible"}:
        raise ModelError("MEDBRIEF_PROVIDER 必须为 rules、ollama 或 compatible")
    return {"version": 1, "provider": provider, "model": model if provider != "rules" else "",
            "synthetic_only": provider == "compatible"}


def require_demo_consent(payload):
    if model_status()["synthetic_only"] and payload.get("synthetic_demo") is not True:
        raise ValueError("外部 API 演示模式仅处理已确认的合成病例和演示指令")


def infer(task, data):
    config = model_status()
    provider = config["provider"]
    if provider == "rules":
        return None
    if not config["model"]:
        raise ModelError("请配置 MEDBRIEF_MODEL")
    messages = [{"role": "system", "content": task},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False)}]
    body = {"model": config["model"], "messages": messages, "stream": False}
    headers = {"Content-Type": "application/json"}
    if provider == "ollama":
        url = "http://127.0.0.1:11434/api/chat"
        body["format"] = "json"
    else:
        base = os.getenv("MEDBRIEF_API_BASE", "").strip().rstrip("/")
        parts = urlsplit(base)
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise ModelError("MEDBRIEF_API_BASE 需要 HTTPS 服务根地址，可含 /v1")
        key = os.getenv("MEDBRIEF_API_KEY", "").strip()
        if not key:
            raise ModelError("服务端缺少 MEDBRIEF_API_KEY")
        headers["Authorization"] = "Bearer " + key
        url = base + "/chat/completions"
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        req = Request(url, data=json.dumps(body).encode(), headers=headers)
        with opener.open(req, timeout=90) as response:
            result = json.load(response)
        message = result["message"] if provider == "ollama" else result["choices"][0]["message"]
        content = message["content"].strip()
        if content.startswith("```") and content.endswith("```"):
            content = content.split("\n", 1)[-1][:-3]
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError()
        return parsed
    except (URLError, OSError, KeyError, IndexError, ValueError, TypeError, AttributeError):
        raise ModelError("模型调用失败或返回格式不符，请检查服务地址、模型、凭据与 JSON 输出能力") from None
