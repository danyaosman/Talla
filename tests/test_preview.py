import asyncio
import io
import time
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

from talla import preview_media as media, lab
from talla.main import app,principal,sessions
from talla.image_provider import MockPreview, NanoBanana


def image(fmt="PNG",size=(128,192)):
    buf = io.BytesIO()
    Image.new("RGB",size,"ivory").save(buf,fmt)
    return buf.getvalue()


@pytest.fixture
def user():
    owner = uuid4().hex
    app.dependency_overrides[principal] = lambda:owner
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def post(client,path,data,key=None):
    return client.post("/v1/"+path,json=data,headers={"Idempotency-Key":key or uuid4().hex})


def look(client,prompt="Men casual separates"):
    result = post(client,"outfits/recommend",{"prompt":prompt}).json()
    return {k:result[k] for k in ("outfitId","version","sessionId")}


def grant(client,sid,scope,**extra):
    response = post(client,"consents",dict(sessionId=sid,scope=scope,provider="mock",
                                          policyVersion="photo-1",**extra))
    assert response.status_code==201,response.text
    return response.json()["consentId"]


def upload(client,sid,raw=None,consent=None):
    cid = consent or grant(client,sid,"photoUpload")
    return client.post("/v1/assets",headers={"Idempotency-Key":uuid4().hex,"Upload-Consent-Id":cid},
        files={"file":("ref.png",image() if raw is None else raw,"image/png")},
        data={"purpose":"reference","uploadConsentId":cid})


def prepare(client):
    body = look(client)
    sid = body["sessionId"]
    res = upload(client,sid)
    assert res.status_code==201,res.text
    photo = res.json()["assetId"]
    cid = grant(client,sid,"preview",assetIds=[photo],outfitId=body["outfitId"],version=body["version"])
    return dict(body,photoId=photo,consentId=cid)


def wait(client,jid):
    for _ in range(100):
        job = client.get("/v1/tryons/"+jid).json()
        if job["status"] in {"completed","failed","unknown","cancelled"}:
            return job
        time.sleep(.03)
    pytest.fail("Preview deadline")


def test_boundary():
    for fmt in ("PNG","JPEG","WEBP"):
        clean,size = media.clean_image(image(fmt),"image/"+fmt.lower())
        assert size==(128,192) and not Image.open(io.BytesIO(clean)).getexif()
    for raw,mime in [(image(),"image/jpeg"),(b"bad","image/png"),(image()[:35],"image/png"),
                     (image("PNG",(8193,2)),"image/png"),(bytes(media.MAX_BYTES+1),"image/png")]:
        with pytest.raises(HTTPException):
            media.clean_image(raw,mime)


def test_upload_consent_and_private_result(user):
    body = prepare(user)
    path = "/v1/assets/"+body["photoId"]
    assert user.get(path).headers["cache-control"]=="private, no-store"
    assert upload(user,body["sessionId"],b"bad").status_code==422
    assert upload(user,body["sessionId"],consent="invalid").status_code==404
    assert post(user,"tryons",{**body,"consentId":"absent"}).status_code==403
    assert post(user,"tryons",{**body,"version":100}).status_code==409
    key = uuid4().hex
    job = post(user,"tryons",body,key).json()
    assert post(user,"tryons",body,key).json()["jobId"]==job["jobId"]
    assert post(user,"tryons",body).status_code==409
    ready = wait(user,job["jobId"])
    assert ready["status"]=="completed" and ready["provider"]=="mock"
    result = "/v1/assets/"+ready["resultAssetId"]
    assert user.get(result).status_code==200
    previous = app.dependency_overrides[principal]
    app.dependency_overrides[principal] = lambda:"other"
    for target in (path,result,"/v1/tryons/"+job["jobId"]):
        assert user.get(target).status_code==404
        assert user.delete(target).status_code==404
    app.dependency_overrides[principal] = previous
    assert user.delete(path).status_code==204
    assert user.get(result).status_code==404
    assert user.get(path).status_code==404


@pytest.mark.parametrize("action",["cancel","revoke","replace","delete","outfit"])
def test_stale(user,action):
    body = prepare(user)
    jid = post(user,"tryons",body).json()["jobId"]
    if action=="cancel":
        user.delete("/v1/tryons/"+jid)
    elif action=="revoke":
        user.delete("/v1/consents/"+body["consentId"])
    elif action=="replace":
        assert upload(user,body["sessionId"]).status_code==201
    elif action=="delete":
        user.delete("/v1/assets/"+body["photoId"])
    else:
        look(user,"Men dinner under AED 500")
    job = wait(user,jid)
    assert job["status"]=="cancelled" and "resultAssetId" not in job
    assert sessions[body["sessionId"]].preview.jobs[jid].output is None


@pytest.mark.parametrize("failure",["timeout","invalid","quota","lost"])
def test_fail_closed(user,monkeypatch,failure):
    async def edit(*args):
        if failure=="timeout":
            raise TimeoutError
        if failure=="quota":
            raise HTTPException(429,"Rate limit reached.")
        if failure=="lost":
            raise ConnectionError
        return b"bad","image/png",{},0
    monkeypatch.setattr(MockPreview,"edit",edit)
    body = prepare(user)
    jid = post(user,"tryons",body).json()["jobId"]
    job = wait(user,jid)
    assert job["status"]==("unknown" if failure in ("timeout","lost") else "failed")
    assert post(user,"tryons",body).status_code==409


def test_references_and_locks(user,monkeypatch):
    body = look(user,"Women abaya and shoes")
    result = sessions[body["sessionId"]].turns.current
    garments = media.resolve_look(result,1)
    assert len(garments)>1 and any('"category": "abaya"' in g.metadata for g in garments)
    with pytest.raises(HTTPException):
        media.approved_images(garments)
    monkeypatch.setattr(media,"MAX_GARMENTS",1)
    with pytest.raises(HTTPException):
        media.resolve_look(result,1)
    monkeypatch.setattr(media,"MAX_GARMENTS",6)
    first = result["outfits"][0]["items"][0]
    first["variantId"]="invented"
    with pytest.raises(HTTPException):
        media.resolve_look(result,1)
    first["product_id"]="invented"
    with pytest.raises(HTTPException):
        media.resolve_look(result,1)


def test_regeneration(user):
    data = prepare(user)
    parent = post(user,"tryons",data).json()["jobId"]
    wait(user,parent)
    data.update(regenerateOf=parent,consentId=grant(user,data["sessionId"],"preview",
        assetIds=[data["photoId"]],outfitId=data["outfitId"],version=data["version"]))
    assert post(user,"tryons",data).status_code==202
    assert post(user,"tryons",data).status_code==409
    assert len(sessions[data["sessionId"]].preview.jobs)==2


def test_concurrent_requests_and_session_limit(user):
    from concurrent.futures import ThreadPoolExecutor
    data = prepare(user)
    key = uuid4().hex
    with ThreadPoolExecutor(3) as workers:
        results = list(workers.map(lambda _: post(user,"tryons",data,key),range(3)))
    assert len({r.json()["jobId"] for r in results})==1
    state = sessions[data["sessionId"]].preview
    assert len(state.jobs)==1
    for prompt,code in (("Men smart casual",202),("Men separates",429)):
        other = look(user,prompt)
        other["photoId"] = data["photoId"]
        other["consentId"] = grant(user,other["sessionId"],"preview",assetIds=[data["photoId"]],
                                 outfitId=other["outfitId"],version=other["version"])
        assert post(user,"tryons",other).status_code == code
    assert len(state.jobs)==2


def test_session_delete_and_locked_swap(user):
    data = prepare(user)
    sid = data["sessionId"]
    session = sessions[sid]
    old = session.turns.current["outfits"][0]["items"]
    response = post(user,f"sessions/{sid}/looks",dict(outfitId=data["outfitId"],version=data["version"],
                                                    rank=1,replaceId=old[0]["product_id"]))
    assert response.status_code==200
    new = response.json()["outfits"][0]["items"]
    assert old[0] not in new and all(p in new for p in old[1:])
    assert post(user,"tryons",data).status_code==409
    assert user.delete("/v1/sessions/"+sid).status_code==204
    assert session.preview.photo is None and not session.preview.permissions


def test_exif_rotation_and_metadata():
    b = io.BytesIO()
    exif = Image.Exif()
    exif[274] = 6
    exif[270] = "remove this"
    Image.new("RGB",(200,300)).save(b,"JPEG",exif=exif)
    raw, dimensions = media.clean_image(b.getvalue(),"image/jpeg")
    assert dimensions==(300,200) and not Image.open(io.BytesIO(raw)).getexif()


def test_sdk_payload_offline(monkeypatch):
    from google.genai import types
    from contextlib import asynccontextmanager
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from talla import preview_prompt
    monkeypatch.delenv("VTO_SPENDING",raising=False)
    with pytest.raises(HTTPException):
        NanoBanana().reserve()
    refs = tuple(media.Garment(str(i),None,'{"category":"test"}',None) for i in range(2))
    person = image("JPEG")
    inputs = [(str(i),image("JPEG",(150+i,200))) for i in range(2)]
    assert len(preview_prompt.parts(person,refs,inputs))==6
    output = types.Part.from_bytes(data=image(),mime_type="image/png")
    generate = AsyncMock(return_value=SimpleNamespace(parts=[output],candidates=[],usage_metadata=None))
    @asynccontextmanager
    async def client():
        yield SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    monkeypatch.setattr(lab,"client",lambda:SimpleNamespace(aio=client()))
    result = asyncio.run(NanoBanana().edit(person,refs,inputs))
    assert result[0]==image() and generate.await_count==1
    config = generate.call_args.kwargs["config"]
    assert config.image_config.aspect_ratio=="2:3" and config.candidate_count==1
    assert generate.call_args.kwargs["model"]=="gemini-nano-banana-3"
    assert [p.inline_data.data for p in generate.call_args.kwargs["contents"] if p.inline_data]==[
        person,inputs[0][1],inputs[1][1]]


def test_approved_first_image_and_hash(tmp_path,monkeypatch):
    import json
    from hashlib import sha256
    from talla import catalog_lab as cat
    ref = "TALLA-W-009"
    url = "https://example.test/garment.png"
    g = media.Garment(ref,None,'{"primary_color":"black"}',url)
    data = image("PNG",(1024,1024))
    monkeypatch.setattr(cat,"OUTPUT",tmp_path)
    monkeypatch.setattr(cat,"read",lambda path:({},[dict(product_id=ref,image_url=url,
        image_urls=[url],reuse="verified",external_edit="verified",source_permission="verified")],[]))
    (tmp_path/"garments").mkdir()
    file = tmp_path/"garments"/(ref+".png")
    file.write_bytes(data)
    grant = dict(merchant="verified",source_url=url,visual_review="passed",view="garment_only",
                 color="black",variantId=None,sha256=sha256(data).hexdigest())
    (tmp_path/"approvals.json").write_text(json.dumps({ref:grant}))
    assert media.approved_images((g,))[0][0]==grant["sha256"]
    file.write_bytes(image("PNG",(1024,800)))
    with pytest.raises(HTTPException):
        media.approved_images((g,))


def test_provider_identity_gate(monkeypatch):
    monkeypatch.setenv("VTO_APPROVED_UID","founder")
    with pytest.raises(HTTPException,match="account"):
        NanoBanana().reserve("someone-else")
