"""Pin the PS5 title and prove that the patch selection matches its label."""
import json
import os
from pathlib import Path

grid = os.environ["IQ_GRID_0109"]
suffix = {"enabled": "", "disabled": "-control"}[grid]
assert os.environ["PS5LM_VARIANT"] == "V21" + suffix
assert len(list(Path("patches").glob("0109-*.patch"))) == int(grid == "enabled")
app = Path("ps5/app")
main = app / "main.cpp"
source = main.read_text()
boot = "boot version=20 grid=" + grid + " ftp=" + os.environ["PS5LM_V19_FTP"]
assert source.count(boot) == 1
source = source.replace(boot, boot.replace("version=20", "version=21"))
for tag in ("package:", "draft candidates="):
    source = source.replace("V20 " + tag, "V21 " + tag)
param = app / "sce_sys/param.json"
meta = json.loads(param.read_text())
title = meta["localizedParameters"]["en-US"]
assert meta["titleId"] == "PPSA99575" and title["titleName"] == "PS5LM V20" + suffix
title["titleName"] = "PS5LM V21" + suffix
main.write_text(source)
param.write_text(json.dumps(meta, indent=2) + "\n")
