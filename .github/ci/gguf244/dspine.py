"""Export the pinned Tencent b8 file only. No remote code and no target model download."""
from pathlib import Path
import json
import re

import gguf
from gguf.quants import quantize
import numpy as np
import torch
from safetensors import safe_open

HASH="4ff56fbd6f3076f0ba9ff1545118d53203c0a74bd312d20f7cb6a0aa4e1abe9c"

def export(src):
    cfg=json.loads(src.get("config.json").read_text())["dspine2_config"]
    for key,val in dict(version=2,block_size=8,num_proposals=7,
                        target_layer_ids=[19,23,27,31,35],qsa_target_layers=[23,27,31,35,39],
                        gdn_layer_map=[None,None,34,34,38],
                        gdn_modes=["none","none","readonly","inblock_wy","inblock_wy"],
                        k_sel=2048,w_loc=512,pass1_topk_cand=1024).items():
        if cfg.get(key)!=val:
            raise ValueError("Incompatible Tencent config: "+key)
    path=src.get("model.safetensors",1250<<20)
    if src.info["files"]["model.safetensors"]!=HASH:
        raise ValueError("Different Tencent checkpoint")
    rows=re.findall(r'^\{"([^"]+)",(\d+),(\d+),GGML_TYPE_(\w+)\},$',
                    Path(__file__).with_name("dspine-layout.inc").read_text(),re.M)
    dest=Path("PS5LM-Tencent-DSpine2-b8-Q8_0.gguf")
    writer=gguf.GGUFWriter(str(dest),"dspine2",use_temp_file=True)
    writer.add_name("Tencent DSpine2 b8 Q8_0")
    writer.add_uint32("dspine2.embedding_length",2048)
    writer.add_uint32("dspine2.block_count",5)
    writer.add_string("dspine2.layout","ps5lm-dspine2-v1")
    writer.add_string("dspine2.source_sha256",HASH)
    writer.add_file_type(gguf.LlamaFileType.MOSTLY_Q8_0)
    writer.add_quantization_version(gguf.GGML_QUANT_VERSION)
    with safe_open(str(path),framework="pt",device="cpu") as sd:
        if len(rows)!=244 or set(sd.keys())!={x[0] for x in rows}:
            raise ValueError("Unexpected tensor inventory")
        for name,cols,n,kind in rows:
            data=sd.get_tensor(name)
            if name=="slot_init.up":
                data=data.transpose(1,2)
            data=data.reshape(int(n),int(cols))
            if kind=="I32":
                array=data.to(torch.int32).contiguous().numpy()
            else:
                array=data.float().contiguous().numpy()
                if not np.isfinite(array).all():
                    raise ValueError("Non-finite: "+name)
            if kind=="Q8_0":
                qt=gguf.GGMLQuantizationType.Q8_0
                writer.add_tensor(name,quantize(array,qt),raw_dtype=qt)
            else:
                writer.add_tensor(name,array)
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    return dest
