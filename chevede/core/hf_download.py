"""Processo figlio online: il worker e gli altri servizi rimangono offline."""

import json
import os
import sys
from pathlib import Path


def main() -> None:
    request = json.load(sys.stdin)
    os.environ["HF_HUB_ETAG_TIMEOUT"] = str(request["timeout"])
    os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = str(request["timeout"])
    from huggingface_hub import HfApi, snapshot_download

    token_file = request.get("token_file")
    token = Path(token_file).read_text(encoding="utf-8").strip() if token_file else False
    info = HfApi().model_info(
        request["repo_id"],
        revision=request["revision"],
        token=token,
        timeout=request["timeout"],
    )
    if not info.sha:
        raise ValueError("Il repository non ha una revisione risolta")
    snapshot_download(
        request["repo_id"],
        revision=info.sha,
        local_dir=request["staging"],
        token=token,
        max_workers=request["max_workers"],
    )
    print(json.dumps({"revision": info.sha}))


if __name__ == "__main__":
    main()
