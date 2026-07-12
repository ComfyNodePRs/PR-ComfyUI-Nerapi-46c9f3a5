"""Shared client logic for Nerapi async image generation.

Image generation flow (same endpoint for every model):
  POST {base}/api/generate   -> {"id": ..., "status": ...}
  GET  {base}/api/result?id= -> poll until status == succeeded
  image url at results[0].url

Reference images must be public URLs (base64 is NOT accepted). We upload each
input image to Nerapi's image host and pass back the returned downloadUrl:
  POST {base}/api/upload-token -> {code, data:{token, key, url, downloadUrl}}
  POST {url} (multipart: token, key, file) -> HTTP 200
  then put downloadUrl into the images array.
"""

import io
import time
from urllib.parse import quote

import numpy as np
import requests
import torch
from PIL import Image


DEFAULT_BASE_URL = "https://nerapi.com/v1"

# Aspect ratios supported by both gpt-image-2 and nano-banana-pro (per Nerapi docs).
ASPECT_RATIOS = [
    "auto",
    "1:1",
    "16:9",
    "9:16",
    "4:3",
    "3:4",
    "3:2",
    "2:3",
    "5:4",
    "4:5",
    "21:9",
]


def tensor_to_png_bytes(image_tensor):
    """Single ComfyUI IMAGE tensor [H,W,C] (0-1 float) -> PNG bytes."""
    arr = (image_tensor.cpu().numpy() * 255.0).clip(0, 255).astype(np.uint8)
    pil = Image.fromarray(arr)
    buf = io.BytesIO()
    pil.save(buf, format="PNG")
    return buf.getvalue()


def bytes_to_tensor(img_bytes):
    """Raw image bytes -> ComfyUI IMAGE tensor [1,H,W,3] float 0-1."""
    pil = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    arr = np.array(pil).astype(np.float32) / 255.0
    return torch.from_numpy(arr)[None, ...]


def _upload_one(base, api_headers, png_bytes):
    """Upload a single PNG to the Nerapi image host, return its downloadUrl."""
    # 1. request a one-time upload credential
    try:
        tr = requests.post(base + "/api/upload-token", json={"sux": "png"},
                           headers=api_headers, timeout=60)
    except requests.RequestException as e:
        raise RuntimeError("[Nerapi] upload-token request failed: %s" % e)
    if tr.status_code != 200:
        raise RuntimeError("[Nerapi] upload-token failed (%s): %s" % (tr.status_code, tr.text[:300]))
    data = (tr.json() or {}).get("data") or {}
    token = data.get("token")
    key = data.get("key")
    url = data.get("url")
    download_url = data.get("downloadUrl")
    if not all([token, key, url, download_url]):
        raise RuntimeError("[Nerapi] upload-token missing fields: %s" % data)

    # 2. direct-upload the image to the host (no auth header; token is in the form)
    files = {"file": ("image.png", png_bytes, "image/png")}
    form = {"token": token, "key": key}
    try:
        ur = requests.post(url, data=form, files=files, timeout=120)
    except requests.RequestException as e:
        raise RuntimeError("[Nerapi] image host upload failed: %s" % e)
    if ur.status_code != 200:
        raise RuntimeError("[Nerapi] image host upload failed (%s): %s" % (ur.status_code, ur.text[:300]))

    # 3. downloadUrl is what the generation endpoint consumes
    return download_url


def upload_images_to_host(base_url, api_key, image_batch):
    """ComfyUI IMAGE batch [B,H,W,C] -> list of public downloadUrl strings."""
    if image_batch is None:
        return []
    base = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    api_headers = {"Authorization": "Bearer " + (api_key or "").strip()}
    urls = []
    for i in range(image_batch.shape[0]):
        urls.append(_upload_one(base, api_headers, tensor_to_png_bytes(image_batch[i])))
    return urls


def run_generation(base_url, api_key, payload, poll_interval=3.0, timeout=300):
    """Submit a generation task and poll until it finishes.

    Returns a ComfyUI IMAGE tensor [1,H,W,3]. Raises on failure/timeout.
    """
    api_key = (api_key or "").strip()
    if not api_key:
        raise ValueError("[Nerapi] api_key is empty. Please paste your nerapi API key.")
    if not str(payload.get("prompt", "")).strip():
        raise ValueError("[Nerapi] prompt is empty.")

    base = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    headers = {
        "Authorization": "Bearer " + api_key,
        "Content-Type": "application/json",
    }

    submit_url = base + "/api/generate"
    try:
        r = requests.post(submit_url, json=payload, headers=headers, timeout=60)
    except requests.RequestException as e:
        raise RuntimeError("[Nerapi] submit request failed: %s" % e)
    if r.status_code != 200:
        raise RuntimeError("[Nerapi] submit failed (%s): %s" % (r.status_code, r.text[:500]))

    data = r.json()
    task_id = data.get("id")
    if not task_id:
        raise RuntimeError("[Nerapi] no task id in response: %s" % data)

    result_url = base + "/api/result?id=" + quote(str(task_id))
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        time.sleep(poll_interval)
        try:
            pr = requests.get(result_url, headers=headers, timeout=60)
        except requests.RequestException as e:
            print("[Nerapi] poll error, retrying: %s" % e)
            continue
        if pr.status_code != 200:
            print("[Nerapi] poll status %s: %s" % (pr.status_code, pr.text[:200]))
            continue
        last = pr.json()
        status = str(last.get("status", "")).lower()
        if status in ("running", "pending", "queued", ""):
            prog = last.get("progress")
            if prog is not None:
                print("[Nerapi] generating... %s%%" % prog)
            continue
        if status == "succeeded":
            results = last.get("results") or []
            if not results or not results[0].get("url"):
                raise RuntimeError("[Nerapi] succeeded but no image url: %s" % last)
            url = results[0]["url"]
            img_resp = requests.get(url, timeout=120)
            if img_resp.status_code != 200:
                raise RuntimeError("[Nerapi] failed to download image (%s)" % img_resp.status_code)
            return bytes_to_tensor(img_resp.content)
        if status == "failed":
            raise RuntimeError("[Nerapi] task failed: %s" % last.get("error", last))
        print("[Nerapi] unknown status '%s', continuing" % status)

    raise RuntimeError("[Nerapi] timed out after %ss. Last response: %s" % (timeout, last))


def upload_many_to_host(base_url, api_key, image_batches):
    """Upload several optional IMAGE inputs to the host.

    image_batches: list of ComfyUI IMAGE tensors (each [B,H,W,C]) or None.
    Returns a flat list of public downloadUrl strings, in input order.
    """
    base = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    api_headers = {"Authorization": "Bearer " + (api_key or "").strip()}
    urls = []
    for batch in image_batches:
        if batch is None:
            continue
        for i in range(batch.shape[0]):
            urls.append(_upload_one(base, api_headers, tensor_to_png_bytes(batch[i])))
    return urls
