"""Optional preset definitions for the Link operator. No network commands or external owner."""
import link_wire as s

DRAFTS={
    0:('atomic-q4','0dab01d64653007f5ad8be7b30953dc4b76f47a9042be11cebf2398a68fe36c5'),
    1:('agent-merge-iq4nl','96ba1d58a15300b1afc61ae077dbf3c1cf9b922a06f9a9fd6e5e356d20b81aa9'),
    2:('dymoo-a-q8','89282031f49476e02d004559fad160a18e222f79d3306cf66e3f1818ba25ac7e'),
    3:('agentionai-q4km','a7df57cf2a5a7ff681dc2fe4570edca4e9ad020470d90f56a9088f7d1ef4eb2d'),
    4:('dymoo-b-q8','61d0cf4f264877d999c2963fc27a428859efa9906ffe0530d4a76c7d27219155'),
    5:('swift-agent-q8','b361a8ea4df5234a3b541c0a8bfb1d06d3eaa841a3626636dd01457a91859971'),
    6:('omkar-v1-q8','70c26f37db6e2a805cb5bb157fd9be3991ca9b552079c6b06c427f247031d1ba'),
    7:('omkar-v3-q8','bb4f3dca9eb4046969259c534c09188c0ac728c0ba0f286d1de0e7671e865f48'),
    8:('incoai-q8','3e70d2780128a34add6a43692abc4e9dd2bf40bccfdd60b9d603cdd7b23eb21a'),
    9:('gufo-q4km','a03cca1d7211e663fd032689fe8c128c7d7e8cb47f19632747875fa75cee0cac'),
    10:('superlogic-q4','09f24bef58f8f4d2ff0cd05c576ff717e1cbede775f1bd6b04a7784f16ec2f72'),
    11:('tencent-dspine2-b8-q8','d7f67b592062cc00a8c719f8c5874698687c652ccf0bbc426c92f80147de9862')}
LORA={1:(),2:(),3:(0,),4:(0,),5:(0,),6:(1,),7:(1,),8:(1,),
      9:(2,),10:(2,),11:(2,),12:(0,1),13:(0,2),14:(1,2),15:(0,1,2)}
PAIRS=(1,250,2)
SPLIT={2,6,7,8,12,14,15}
IDS=('ae9cbf090cf87d4f43ff785626710b5197baea2167ae5554963cc84ec8d54f7d',
     'ef65ec7e1c07e13704793b5284ae9a2ba6ac1ab7cf436dcf58757be3d206b439',
     '135fa675f82ff8399207c94bcb3a746ab24ae8f6b3cc8e1de078b9d8031179f7')

def preset(doc,base,case,number):
    s.require(type(case) is int and case in LORA and number in DRAFTS,'case or draft')
    pct=(25,50,100)[(case-3)%3] if 3<=case<=11 else 25
    changes=dict(draft244=DRAFTS[number][1],loras244={IDS[i]:pct for i in LORA[case]})
    target=s.target244(base,changes,doc)
    # Controls are isolated even with zero active adapters and cannot be promoted.
    target['#weights']=str(2+int(case in SPLIT))+target['#weights'][1:]
    return target

def evidence(doc,rows,case):
    """Verify that the selected LoRAs were actually bound on the target."""
    label=f"mix244 active={doc['weights244']} target={len(LORA[case])} draft_lora=0 split={int(case in SPLIT)} pairs={sum(PAIRS[i] for i in LORA[case])}"
    s.require([m for m in rows if m.startswith('mix244 ')]==[label],'wrong trial')
