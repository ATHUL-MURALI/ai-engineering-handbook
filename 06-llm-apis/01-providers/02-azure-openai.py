"""Azure OpenAI: deployment names, the v1 API, content filters, and one
provider-agnostic wrapper so your app code doesn't care which you use.

Run:  python 02-azure-openai.py
Needs: AZURE_OPENAI_ENDPOINT in .env (keyless via `az login`, or + AZURE_OPENAI_API_KEY)
       - falls back to OPENAI_API_KEY to show the contrast
Full story (quotas, 429s, the app on Azure): 24-cloud-azure/01-ai-services/01-azure-openai
"""

import os
from typing import Protocol

from dotenv import load_dotenv

load_dotenv()

# In Azure you call a DEPLOYMENT. Keep the mapping in config, not in code.
DEPLOYMENTS = {
    "fast": os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini"),
    "strong": os.getenv("AZURE_OPENAI_DEPLOYMENT_STRONG", "gpt-4.1"),
}

# Model ids for direct OpenAI, same logical tiers.
OPENAI_MODELS = {"fast": "gpt-4.1-mini", "strong": "gpt-4.1"}


class TextGenerator(Protocol):
    def generate(self, tier: str, system: str, user: str) -> str: ...


class AzureBackend:
    def __init__(self) -> None:
        from openai import OpenAI

        endpoint = os.environ["AZURE_OPENAI_ENDPOINT"].rstrip("/")
        # Keyless is the default (Entra ID: `az login` locally, managed identity in
        # Azure; role "Cognitive Services OpenAI User"). A key is only the fallback.
        key = os.getenv("AZURE_OPENAI_API_KEY")
        if not key:
            from azure.identity import DefaultAzureCredential, get_bearer_token_provider

            key = get_bearer_token_provider(  # a callable: fresh token per request
                DefaultAzureCredential(), "https://ai.azure.com/.default"
            )
        self.auth = "api key" if isinstance(key, str) else "Entra ID (keyless)"

        # The v1 API: the plain OpenAI client at <endpoint>/openai/v1/, no api_version.
        # (Older code uses AzureOpenAI(azure_endpoint=..., api_version="2024-10-21").)
        self.client = OpenAI(
            base_url=f"{endpoint}/openai/v1/",
            api_key=key,
            timeout=30.0,
            max_retries=3,
        )

    def generate(self, tier: str, system: str, user: str) -> str:
        res = self.client.responses.create(
            model=DEPLOYMENTS[tier],  # <-- DEPLOYMENT name, not model id
            instructions=system,
            input=user,
            temperature=0.3,
            max_output_tokens=300,
        )

        # Azure-specific: the content filter can stop the answer. That is a normal
        # outcome, not an error. (A filtered PROMPT fails with a 400, code
        # "content_filter" - catch openai.BadRequestError for that.)
        if res.status == "incomplete" and res.incomplete_details \
                and res.incomplete_details.reason == "content_filter":
            return "[blocked by Azure content filter]"

        return res.output_text


class OpenAIBackend:
    def __init__(self) -> None:
        from openai import OpenAI

        self.client = OpenAI(timeout=30.0, max_retries=3)

    def generate(self, tier: str, system: str, user: str) -> str:
        res = self.client.responses.create(
            model=OPENAI_MODELS[tier],  # <-- model id
            instructions=system,
            input=user,
            temperature=0.3,
            max_output_tokens=300,
        )
        return res.output_text


def pick_backend() -> tuple[str, TextGenerator]:
    if os.getenv("AZURE_OPENAI_ENDPOINT"):
        backend = AzureBackend()
        return f"azure ({backend.auth})", backend
    if os.getenv("OPENAI_API_KEY"):
        return "openai", OpenAIBackend()
    raise SystemExit("Set AZURE_OPENAI_ENDPOINT (az login or AZURE_OPENAI_API_KEY) "
                     "or OPENAI_API_KEY in .env")


def main() -> None:
    name, backend = pick_backend()
    print(f"backend: {name}")
    print(f"tier->target mapping: "
          f"{DEPLOYMENTS if name.startswith('azure') else OPENAI_MODELS}\n")

    out = backend.generate(
        "fast",
        system="You are terse.",
        user="In one sentence: what is the difference between a deployment and a model?",
    )
    print(out.strip())

    print("\n" + "=" * 70)
    print("Porting checklist OpenAI -> Azure:")
    for line in [
        "keep the OpenAI client; set base_url=<endpoint>/openai/v1/ (no api_version)",
        "replace model ids with deployment names (keep a config map)",
        "auth: Entra ID token provider as api_key (managed identity), key only as fallback",
        "check feature availability per region (newest models, batch, some tools)",
        "handle content_filter as a normal outcome (400 on the prompt, incomplete answer)",
        "size retries against YOUR deployment's TPM, not a shared pool",
    ]:
        print("  -", line)


if __name__ == "__main__":
    main()
