# Azure OpenAI

> The full story (quotas and 429s, content-filter errors, running the topic-19 app on Azure) is
> in topic 24 `01-ai-services/01-azure-openai`. This file is the provider comparison.

## What it is

The same OpenAI models, served from **your** Azure subscription, in **your** region,
under Azure's identity, networking and compliance controls. This is what most
enterprises actually deploy.

## The four differences that matter

1. **You call a deployment, not a model.** You create a *deployment* in Azure (a
   named instance of a model) and pass the deployment name where you'd normally
   pass the model id. They're often named the same thing; they're not the same
   thing.
2. **Your own endpoint.** Every call targets your resource URL. With the **v1 API**
   (since August 2025) that is simply `base_url=f"{endpoint}/openai/v1/"` on the
   normal `OpenAI` client, with no `api_version` to pin.
3. **Auth should be Entra ID**, not a key. Managed identity means no secret in your
   config at all; the key is only a fallback.
4. **Quota is per deployment**, in TPM (tokens per minute) and RPM. You assign it;
   you can also buy Provisioned Throughput Units for guaranteed capacity.

## Code

```python
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

key = os.getenv("AZURE_OPENAI_API_KEY") or get_bearer_token_provider(
    DefaultAzureCredential(), "https://ai.azure.com/.default"      # keyless by default
)
client = OpenAI(base_url=f"{os.environ['AZURE_OPENAI_ENDPOINT']}/openai/v1/", api_key=key)

res = client.responses.create(
    model="gpt-4.1-mini-prod",   # <- DEPLOYMENT name
    input="hi",
)
```

`api_key` accepts the token provider (a callable), and the client asks it for a
fresh token before each request. Locally `DefaultAzureCredential` uses `az login`;
in Azure it uses the app's managed identity (role *Cognitive Services OpenAI User*).

Older code uses `AzureOpenAI(azure_endpoint=..., api_version="2024-10-21",
azure_ad_token_provider=...)`. It still works, but don't write new code that way.

## Migrating from OpenAI to Azure

The rest of your code doesn't change: it is the same client and the same Responses
API. Your checklist:

- Keep the `OpenAI` client; set `base_url=<endpoint>/openai/v1/` (no `api_version`).
- Replace model ids with deployment names (keep a mapping in config).
- Sign in with an Entra ID token provider; use a key only as the fallback.
- Check feature availability: the newest models, batch and some tools arrive on
  Azure on their own schedule and vary by region.
- Re-tune retry logic against your deployment's TPM, not OpenAI's shared limits.

## Extras you get on Azure

- **Content filters** you configure yourself (severity thresholds per category). A
  filtered prompt fails with a 400 `content_filter`; a filtered answer comes back
  incomplete (`incomplete_details.reason == "content_filter"`).
- **Private networking** (VNet, Private Link), customer-managed keys.
- **Azure AI Search** next to the model for managed RAG (topic 24 `01-ai-services/02`).
- Regional and data-zone (EU/US) data residency.

## Gotchas

- A 404 usually means "deployment name wrong" (or a `base_url` without `/openai/v1/`),
  not "model doesn't exist".
- A 429 on Azure means *your* quota, and won't fix itself by waiting a few ms —
  scale the deployment or spread load across regions.
- Content filters can block a response entirely; handle `content_filter` explicitly,
  it is not a bug.
- Feature parity gaps are the main porting pain: check before promising.

## Try it yourself

Run the example: an Azure client on the v1 API (keyless with `az login`, or a key as
the fallback), a deployment-name mapping, content-filter handling, and the same call
written for both OpenAI and Azure behind one interface. With no settings it tells you
what to set: `AZURE_OPENAI_ENDPOINT` (plus `az login` or `AZURE_OPENAI_API_KEY`), or
`OPENAI_API_KEY`.
