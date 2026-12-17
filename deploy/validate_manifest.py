"""Validate a digest manifest against GitHub's successful release-run metadata."""
import json
import re
import sys
from pathlib import Path

def validate(manifest,run,repository,run_id):
    if str(run.get("id"))!=str(run_id) or run.get("event")!="push" or run.get("conclusion")!="success":
        raise ValueError("Release run must be a successful tag-push run.")
    if str(run.get("path","")).split("@",1)[0]!=".github/workflows/release.yml":
        raise ValueError("Wrong workflow.")
    if run.get("head_repository",{}).get("full_name","").lower()!=repository.lower():
        raise ValueError("Wrong source repository.")
    version=manifest.get("version","")
    commit=manifest.get("commit","")
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:-rc\.[0-9]+)?",version):
        raise ValueError("Invalid version.")
    if not re.fullmatch(r"[a-f0-9]{40}",commit) or run.get("head_sha")!=commit:
        raise ValueError("Commit mismatch.")
    if str(manifest.get("run_id"))!=str(run_id):
        raise ValueError("Run ID mismatch.")
    prefix="ghcr.io/"+repository.lower()
    for kind in ("backend","web"):
        ref=manifest.get(kind,"")
        if not re.fullmatch(re.escape(prefix+"-"+kind+"@sha256:")+r"[a-f0-9]{64}",ref):
            raise ValueError("Wrong image repository or invalid digest.")
    return {k:manifest[k] for k in ("version","commit","backend","web")}

if __name__=="__main__":
    _,manifest_file,run_file,repository,run_id=sys.argv
    try:
        result=validate(json.loads(Path(manifest_file).read_text()),json.loads(Path(run_file).read_text()),repository,run_id)
    except (ValueError,KeyError,TypeError,AttributeError) as exc:
        raise SystemExit("Release manifest validation failed.") from None
    for k,v in result.items():print(f"{k}={v}")
