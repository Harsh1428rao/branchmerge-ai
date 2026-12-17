"""Provenance, replacement validation and conflict candidates."""
import re
from fastapi import HTTPException

MAX_SOURCES = 12

def source_ids(requested, allowed, *, strict=True):
    valid = set(allowed)
    result = []
    for mid in requested or []:
        if isinstance(mid,bool) or not isinstance(mid,int) or mid not in valid:
            if strict: raise HTTPException(422, "Source messages must belong to the original branch.")
            continue
        if mid not in result: result.append(mid)
    if len(result)>MAX_SOURCES and strict:
        raise HTTPException(422, f"Select at most {MAX_SOURCES} source messages.")
    return result[:MAX_SOURCES]

def branch_message_ids(c, branch_id):
    return [r["id"] for r in c.execute("SELECT id FROM messages WHERE chat_id=%s ORDER BY id",(branch_id,)).fetchall()]

def validate_supersession(draft, old):
    if not old or old.get("status")!="merged" or old.get("superseded_by") is not None:
        raise HTTPException(409,"The previous artifact is no longer eligible for replacement.")
    if draft["parent_id"]!=old["parent_id"] or draft["branch_id"]!=old["branch_id"]:
        raise HTTPException(409,"A replacement must belong to the original branch and parent.")
    if draft.get("supersedes_id")!=old["id"]:
        raise HTTPException(409,"Invalid replacement relationship.")

def norm(text, words):
    text = text.lower()
    text = re.sub(r"\b(?:authn|auth)\b","authentication",text)
    text = re.sub(r"\b401\s+unauthori[sz]ed\b","401",text)
    return words(text)

def overlap(x,y):
    return len(x&y)/max(1,len(x|y))

def conflict_pairs(rows, words):
    """Candidates only. Similar problem and materially different fix; not logical proof."""
    result=[]
    for i,a in enumerate(rows):
        for b in rows[i+1:]:
            p=overlap(norm(a["problem"],words),norm(b["problem"],words))
            f=overlap(norm(a["fix"],words),norm(b["fix"],words))
            neg=lambda s: bool(re.search(r"\b(?:not|never|disable|remove|without|deny)\b",s.lower()))
            if p>=.35 and a["fix"].strip().lower()!=b["fix"].strip().lower() and (f<.75 or neg(a["fix"])!=neg(b["fix"])):
                result.append({"first_id":a["id"],"second_id":b["id"],"problem_overlap":round(p,3),"fix_overlap":round(f,3),"reason":"Similar problem with different proposed fixes. Review context before choosing a resolution."})
    return result
