"""独立测试脚本：不依赖 ComfyUI，直接验证 Nerapi API 是否可用。

用法：
    python test_api.py --key sk-你的key --model gpt-image-2 --prompt "一只戴墨镜的柴犬"
    python test_api.py --key sk-你的key --model nano-banana-pro --size 1K --ratio 16:9

成功会把图片存成 nerapi_test_output.png。
"""

import argparse
import time
from urllib.parse import quote

import requests

BASE = "https://nerapi.com/v1"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True, help="Nerapi API key (sk-...)")
    ap.add_argument("--model", default="gpt-image-2",
                    help="gpt-image-2 或 nano-banana-pro")
    ap.add_argument("--prompt", default="一只戴墨镜的柴犬，电影感灯光")
    ap.add_argument("--ratio", default="1:1")
    ap.add_argument("--size", default="1K", help="仅 nano-banana 用：1K/2K/4K")
    ap.add_argument("--out", default="nerapi_test_output.png")
    args = ap.parse_args()

    headers = {"Authorization": "Bearer " + args.key.strip(),
               "Content-Type": "application/json"}
    payload = {
        "model": args.model,
        "prompt": args.prompt,
        "images": [],
        "aspectRatio": args.ratio,
        "replyType": "async",
    }
    if args.model.startswith("nano-banana"):
        payload["imageSize"] = args.size

    print("→ 提交任务:", payload)
    r = requests.post(BASE + "/api/generate", json=payload, headers=headers, timeout=60)
    print("  submit HTTP", r.status_code, r.text[:300])
    r.raise_for_status()
    task_id = r.json().get("id")
    if not task_id:
        raise SystemExit("没拿到 task id，检查 key/模型名/余额")

    print("→ 轮询结果 id =", task_id)
    result_url = BASE + "/api/result?id=" + quote(task_id)
    for _ in range(120):
        time.sleep(3)
        pr = requests.get(result_url, headers=headers, timeout=60)
        if pr.status_code != 200:
            print("  poll HTTP", pr.status_code, pr.text[:200]); continue
        j = pr.json()
        status = str(j.get("status", "")).lower()
        print("  status:", status, "progress:", j.get("progress"))
        if status == "succeeded":
            url = j["results"][0]["url"]
            print("→ 下载图片:", url[:80], "...")
            img = requests.get(url, timeout=120)
            open(args.out, "wb").write(img.content)
            print("✅ 成功！已保存到", args.out)
            return
        if status == "failed":
            raise SystemExit("任务失败: %s" % j.get("error", j))
    raise SystemExit("超时未完成")


if __name__ == "__main__":
    main()
