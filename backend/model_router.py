"""Server-configured model routing. No user-supplied URLs, model IDs, or keys."""
import os
import time
from dataclasses import dataclass
from fastapi import HTTPException
from usage import extract_usage
from observability import METRICS, observe_provider, provider_outcome

PROVIDERS = {
    "groq": ("GROQ_API_KEY", "https://api.groq.com/openai/v1", "openai/gpt-oss-20b"),
    "openai": ("OPENAI_API_KEY", "https://api.openai.com/v1", "gpt-4.1-mini"),
}

@dataclass(frozen=True)
class Profile:
    provider: str
    model: str

@dataclass(frozen=True)
class Result:
    content: str
    counts: tuple | None
    provider: str
    model: str
    elapsed_ms: int
    attempts: int
    requested_profile: str

class ProviderFailure(HTTPException):
    def __init__(self, status, detail, retryable=False,category="invalid"):
        super().__init__(status, detail)
        self.retryable = retryable
        self.category = category

def configured(env=None):
    env = os.environ if env is None else env
    primary = env.get("AI_PROVIDER", "openai").strip().lower()
    profiles = {}
    for provider, (key, _, default_model) in PROVIDERS.items():
        if env.get(key, "").strip():
            model = (env.get(provider.upper() + "_CHAT_MODEL") or
                     (env.get("CHAT_MODEL") if provider == primary else None) or default_model)
            profiles[provider] = Profile(provider, model)
    return primary, profiles

def catalog(demo=False, env=None):
    primary, profiles = configured(env)
    if demo:
        return [{"id":"default","provider":"demo","model":"simulated"}]
    rows = [{"id":k,"provider":v.provider,"model":v.model} for k,v in profiles.items()]
    return ([{"id":"default","provider":primary,"model":profiles[primary].model}]
            if primary in profiles else []) + rows

def candidates(requested="default", allow_fallback=False, env=None):
    primary, profiles = configured(env)
    selected = primary if requested == "default" else requested
    if requested not in ("default", *PROVIDERS):
        raise HTTPException(422,"Unknown model profile.")
    if selected not in profiles:
        raise HTTPException(503,"Requested model profile is not configured on the server.")
    others = [v for k,v in profiles.items() if k!=selected] if allow_fallback else []
    return [profiles[selected], *others]

def validate_selection(requested, allow_fallback, demo=False):
    if demo:
        if requested != "default":
            raise HTTPException(422,"Demo mode supports only the default profile.")
    else:
        candidates(requested, allow_fallback)

def sdk_client(profile):
    from openai import OpenAI
    key,url,_=PROVIDERS[profile.provider]
    return OpenAI(api_key=os.environ[key].strip(),base_url=url,timeout=45,max_retries=0)

def normalize_error(exc,profile):
    from openai import APIConnectionError, APIStatusError
    prefix=profile.provider+": "
    if isinstance(exc,APIConnectionError):
        return ProviderFailure(503,prefix+"connection failed or timed out.",True)
    if isinstance(exc,APIStatusError):
        status=exc.status_code
        if status==429:
            return ProviderFailure(429,prefix+"rate limit or quota reached.",True)
        if status>=500:
            return ProviderFailure(502,prefix+f"upstream HTTP {status}.",True)
        if status in (401,403):
            return ProviderFailure(502,prefix+"access denied; check API key, permissions and network.",category="access_denied")
        return ProviderFailure(502,prefix+f"upstream HTTP {status}; check model and configuration.")
    return ProviderFailure(502,prefix+"invalid or empty provider response.")

def complete_transport(profile,messages,structured):
    options={"response_format":{"type":"json_object"}} if structured else {}
    try:
        with sdk_client(profile) as client:
            response=client.chat.completions.create(model=profile.model,messages=messages,**options)
            content=response.choices[0].message.content
            if not content or not content.strip():
                raise ProviderFailure(502,profile.provider+": empty provider response.")
            return content,extract_usage(response)
    except ProviderFailure:
        raise
    except Exception as exc:
        raise normalize_error(exc,profile) from exc

def stream_transport(profile,messages):
    options={"stream_options":{"include_usage":True}} if profile.provider=="openai" else {}
    try:
        with sdk_client(profile) as client, client.chat.completions.create(
            model=profile.model,messages=messages,stream=True,**options) as stream:
            for chunk in stream:
                content=chunk.choices[0].delta.content if chunk.choices else None
                yield content,extract_usage(chunk)
    except Exception as exc:
        raise normalize_error(exc,profile) from exc

def complete(messages,structured=False,requested="default",allow_fallback=False,*,transport=None,env=None):
    transport=transport or complete_transport
    profiles=candidates(requested,allow_fallback,env)
    start=time.monotonic()
    mode="summary" if structured else "chat"
    for attempt,profile in enumerate(profiles,1):
        began=time.monotonic();outcome="unknown"
        if attempt>1:METRICS.add("provider_fallbacks_total",(profile.provider,))
        try:
            content,counts=transport(profile,messages,structured)
            outcome="success"
            return Result(content,counts,profile.provider,profile.model,int((time.monotonic()-start)*1000),attempt,requested)
        except ProviderFailure as exc:
            outcome=provider_outcome(exc)
            if not exc.retryable or attempt==len(profiles):raise
        finally:observe_provider(profile.provider,mode,outcome,time.monotonic()-began)

def stream(messages,requested="default",allow_fallback=False,*,transport=None,env=None):
    """Yield chunks and then a Result. Never switch providers after visible text."""
    transport=transport or stream_transport
    profiles=candidates(requested,allow_fallback,env)
    start=time.monotonic()
    for attempt,profile in enumerate(profiles,1):
        parts=[];counts=None
        began=time.monotonic();outcome="cancelled"
        if attempt>1:METRICS.add("provider_fallbacks_total",(profile.provider,))
        try:
            for content,usage in transport(profile,messages):
                counts=usage or counts
                if content:
                    parts.append(content)
                    yield content
            if not parts:raise ProviderFailure(502,profile.provider+": empty provider response.")
            outcome="success"
            yield Result("".join(parts),counts,profile.provider,profile.model,int((time.monotonic()-start)*1000),attempt,requested)
            return
        except ProviderFailure as exc:
            outcome=provider_outcome(exc)
            if parts or not exc.retryable or attempt==len(profiles):raise
        except Exception:
            outcome="unknown"
            raise
        finally:observe_provider(profile.provider,"stream",outcome,time.monotonic()-began)
