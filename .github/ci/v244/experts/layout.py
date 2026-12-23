"""Swift v2 IQ2_S first shard. Positions are absolute bytes from PS5LM #60 W/G.
Every input must match the pinned whole-file digest, even skipped metadata.
"""
import struct

INPUT = "Swift-Qwen4-35B-A3B-Abliterated-v2-IQ2_S-00001-of-00002.gguf"
OUTPUT = "Swift-v2-IQ2_S-Experts-PS5LM.gguf"
SOURCE_SHA = "3c9904f4b51fe6df328a21b0e5efce3d70caa2660b1c8cfd3f8061c7142d7554"
SOURCE_BYTES = 14_020_075_488
PAGE = 4096
PAYLOAD = 11_458_838_528
# File offsets by logical projection, in Gate, Up, Down order.
OFFSETS = (
    (768831968, 857641440, 665350624),
    (1077167328, 1165976800, 973685984),
    (1427609568, 1516419040, 1324128224),
    (1744155360, 1832964832, 1640674016),
    (2047960800, 2136770272, 1944479456),
    (2356296160, 2445105632, 2252814816),
    (2664631520, 2753440992, 2561150176),
    (2981177312, 3069986784, 2877695968),
    (3284982752, 3373792224, 3181501408),
    (3593318112, 3682127584, 3489836768),
    (3901653472, 3990462944, 3798172128),
    (4218199264, 4307008736, 4114717920),
    (4522004704, 4610814176, 4418523360),
    (4830340064, 4919149536, 4726858720),
    (5138675424, 5227484896, 5035194080),
    (5455221216, 5544030688, 5351739872),
    (5759026656, 5847836128, 5655545312),
    (6067362016, 6156171488, 5963880672),
    (6375697376, 6464506848, 6272216032),
    (6692243168, 6781052640, 6588761824),
    (6996048608, 7084858080, 6892567264),
    (7304383968, 7393193440, 7200902624),
    (7612719328, 7701528800, 7509237984),
    (7929265120, 8018074592, 7825783776),
    (8245653472, 8334462944, 8129589216),
    (8566571744, 8655381216, 8450507488),
    (8887490016, 8976299488, 8771425760),
    (9216618720, 9305428192, 9100554464),
    (9533007072, 9621816544, 9416942816),
    (9853925344, 9942734816, 9737861088),
    (10174843616, 10263653088, 10058779360),
    (10503972320, 10592781792, 10387908064),
    (10820360672, 10925947360, 10704296416),
    (11174833376, 11280420064, 11058769120),
    (11529306080, 11634892768, 11413241824),
    (11891989216, 11997575904, 11775924960),
    (12241932000, 12347518688, 12125867744),
    (12596404704, 12701991392, 12480340448),
    (12950877408, 13056464096, 12834813152),
    (13313560544, 13419147232, 13197496288),
)


def widths(layer):
    gate = (328 if layer < 32 else 392) * 1024
    return gate, gate, (392 if layer < 24 else 440) * 1024


def string(text):
    data = text.encode("ascii")
    return struct.pack("<Q", len(data)) + data


def header():
    # Opaque GGML_TYPE_I8 containers. Never advertise these as model weights.
    fields = {
        "general.architecture": "ps5lm-experts",
        "general.name": "Swift v2 IQ2_S expert-major",
        "ps5lm.source_sha256": SOURCE_SHA,
        "ps5lm.layout": "v1:gate,up,down:256:identity",
        "ps5lm.shapes": "gate=2048x512;up=2048x512;down=512x2048",
        "ps5lm.types": "0-23:iq2_s,iq2_s,iq3_xxs;24-31:iq2_s,iq2_s,iq3_s;32-39:iq3_xxs,iq3_xxs,iq3_s",
        "general.alignment": PAGE,
    }
    out = bytearray(struct.pack("<4sIQQ", b"GGUF", 3, 40, len(fields)))
    for k, value in fields.items():
        out += string(k)
        out += struct.pack("<II", 4, value) if isinstance(value, int) else struct.pack("<I", 8) + string(value)
    offset = 0
    for i, coords in enumerate(OFFSETS):
        w = widths(i)
        size = 256 * sum(w)
        out += string(f"blk.{i}.experts") + struct.pack("<IQIQ", 1, size, 24, offset)
        offset += size
        if not (coords[2] + 256*w[2] <= coords[0] and coords[0] + 256*w[0] <= coords[1] and
                coords[1] + 256*w[1] <= (OFFSETS[i+1][2] if i < 39 else SOURCE_BYTES)):
            raise ValueError("invalid input extent")
    if len(OFFSETS) != 40 or offset != PAYLOAD or len(out) > PAGE:
        raise ValueError("unexpected GGUF geometry")
    return bytes(out).ljust(PAGE, b"\0")
