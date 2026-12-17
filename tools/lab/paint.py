"""Staging area for the optional showcase art workflow. Never used to build a ROM."""
import hashlib
import io
import json
from pathlib import Path
import urllib.error

from PIL import Image

import ai
from contract import digest


def prepare(out=None, generate=None, scene="swell"):
    briefs = {"swell":"moon.json","orbit":"reef.json","scope":"terminal.json","vector":"vector.json"}
    brief = json.loads(Path(__file__).with_name(briefs[scene]).read_text())
    jobs = brief["jobs"]
    if generate is not None and (generate not in jobs or out is None):
        raise ValueError("choose one listed art job and a staging directory")
    result = {}
    for name,item in jobs.items():
        if generate is not None and generate != name:
            continue
        spec = dict(version=1,model=ai.MODEL,**item)
        references = []
        if "reference" in item:
            parent = item["reference"]
            parent_spec = dict(version=1, model=ai.MODEL, **jobs[parent])
            parent_token = digest(parent_spec)
            if out:
                root = out/(parent+"-"+parent_token[:20])
                src = root/"source.png"
                if src.is_file():
                    data = src.read_bytes()
                    if json.loads((root/"receipt.json").read_text()) != dict(
                            source_sha256=hashlib.sha256(data).hexdigest(),
                            request_sha256=parent_token, model=ai.MODEL):
                        raise ValueError("changed art reference")
                    buffer = io.BytesIO()
                    with Image.open(io.BytesIO(data)) as image:
                        image.save(buffer,format="PNG")
                    references.append(buffer.getvalue())
                    spec["reference_sha256"] = hashlib.sha256(references[0]).hexdigest()
            if not references:
                if generate:
                    raise ValueError("generate or restore the parent reference first")
                result[name] = dict(request=spec,requires=parent_token)
                continue
        token = digest(spec)
        entry = result[name] = dict(request=spec,request_sha256=token)
        if not out:
            continue
        folder = out/(name+"-"+token[:20])
        folder.mkdir(parents=True,exist_ok=True)
        entry.update(folder=str(folder))
        ai._keep(folder/"request.json",(json.dumps(spec,indent=2)+"\n").encode())
        if references:
            ai._keep(folder/"reference.png",references[0])
        raw,receipt,lock = [folder/n for n in ("source.png","receipt.json","pending")]
        if raw.exists() or receipt.exists():
            if not raw.is_file() or not receipt.is_file():
                raise ValueError("incomplete cached image")
            entry["cached"] = True
        elif generate is not None:
            with lock.open("x") as f:
                f.write(token)
            try:
                data = ai.request_image(spec,references)
            except urllib.error.HTTPError as exc:
                raise ValueError(f"image provider returned HTTP {exc.code}, check request before retrying") from None
            ai._keep(raw,data)
            info = dict(model=ai.MODEL,request_sha256=token,source_sha256=hashlib.sha256(data).hexdigest())
            ai._keep(receipt,(json.dumps(info,indent=2)+"\n").encode())
            lock.unlink()
            entry["cached"] = False
        if raw.exists():
            info = json.loads(receipt.read_text())
            if info != dict(model=ai.MODEL,request_sha256=token,source_sha256=hashlib.sha256(raw.read_bytes()).hexdigest()):
                raise ValueError("candidate provenance changed")
            with Image.open(raw) as image:
                image.verify()
                entry.update(size=list(image.size),format=image.format,**info)
    from .harbor import TARGET
    return dict(target=brief.get("target",TARGET),jobs=result)


def stage_pack(root,dest,scene,dimensions,convert,validate):
    """Convert a complete family of cached drawings without a provider or SDK."""
    from .harbor import original,sha
    import tempfile
    if dest.exists():
        raise ValueError("choose a new staging directory")
    brief = prepare(root,scene=scene)
    sources = {}
    manifest = dict(scene=scene,version=1,target=brief["target"],sources={},files={})
    for name,job in brief["jobs"].items():
        if not job.get("cached"):
            raise ValueError(f"missing cached {name}")
        src,info = original(Path(job["folder"]),name,job)
        if src.size!=dimensions[name]:
            raise ValueError(f"review {name} dimensions and crop coordinates")
        sources[name] = src
        manifest["sources"][name] = info
    data = convert(sources)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/"pack"
        stage.mkdir()
        for name,blob in data.items():
            ai._keep(stage/name,blob)
            manifest["files"][name] = sha(blob)
        ai._keep(stage/"pack.json",(json.dumps(manifest,indent=2)+"\n").encode())
        validate(stage)
        stage.rename(dest)
    return dict(folder=str(dest),manifest=manifest)


def read_pack(root,scene,brief,dimensions,sizes):
    """Verify source layout and shared art direction before consuming indexed art."""
    from .harbor import sha
    doc = json.loads((root/"pack.json").read_text())
    if doc.get("version")!=1 or doc.get("scene")!=scene or doc.get("target")!=brief["target"]:
        raise ValueError("unexpected scene or target dimensions")
    refs = {}
    for name,job in brief["jobs"].items():
        source = doc["sources"][name]
        req = dict(source["request"])
        if (source["model"]!=ai.MODEL or digest(req)!=source["request_sha256"]
                or len(bytes.fromhex(source["source_sha256"]))!=32
                or source["size"]!=list(dimensions[name])):
            raise ValueError("changed artwork provenance")
        if "reference" in job:
            token = req.pop("reference_sha256","")
            if len(bytes.fromhex(token))!=32 or refs.setdefault(job["reference"],token)!=token:
                raise ValueError("inconsistent reference artwork")
        if req!=dict(version=1,model=ai.MODEL,**job):
            raise ValueError("changed art request")
    data = {}
    for name,size in sizes.items():
        blob = (root/name).read_bytes()
        if len(blob)!=size or sha(blob)!=doc["files"][name]:
            raise ValueError(f"changed art pack file {name}")
        if name.endswith(".pal") and any(v>127 for v in blob[1::2]):
            raise ValueError("expected BGR555 colours")
        data[name] = blob
    return doc,data
