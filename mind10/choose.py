from .references import *
import shutil
selected={
'm05':(0,'参考草地、立石与横梁。地图上的起点比这张近景远。'),
'm08':(1,'参考庭院、宫殿和金字塔。原图为夜景正中构图，改用箭头指向的偏侧视角。'),
'm15':(32,'采用西侧正视的柱廊与四马战车背面，目标机位后退至林荫道。'),
'm17':(3,'参考挪威近海地貌，未核实箭头的精确观测高度。'),
'm18':(5,'参考自由女神像背侧的火炬、衣褶和冠冕，目标为更远的海面视角。'),
'm24':(0,'参考塔身钢结构和城市背景。具体遮挡取决于拍摄高度。'),
'm27':(0,'参考石块层次和顶部形态。按箭头改变面向，避免照搬棱线视角。'),
'm38':(0,'参考楼顶轮廓和附近街区，航拍视角改为街道仰视。'),
'm46':(0,'参考城堡、城墙和浅色石材。照片机位较高，目标为道路方向。'),
'm49':(3,'参考建筑排列与钟楼形态。全景照片只提供局部参考。')}
maps={z['key']:z for z in json.loads((out/'maps/inputs.json').read_text('utf8'))}
refs={};prompts={}
for k,(i,comment) in selected.items():
    stem=k+'-'+str(i)
    meta=json.loads((root/(stem+'.json')).read_text('utf8'))
    assert meta['license'].startswith('CC') and meta['credit']
    ref=out/'refs'/(k+'.jpg')
    if ref.exists() and ref.read_bytes()!=(root/(stem+'.jpg')).read_bytes():raise ValueError('Existing reference changed')
    shutil.copyfile(root/(stem+'.jpg'),ref)
    refs[k]={**meta,'comment':comment,'sha256':hashlib.sha256(ref.read_bytes()).hexdigest()}
    prompts[k]=maps[k]['prompt'].strip()+'\n'+loc[k]['scene']+'\nUse the attached real photograph for identity, shape and material cues. The requested camera position and direction take priority over the reference framing. Create one coherent, realistic daylight photograph of the place at that angle, with natural lighting and plausible perspective. No map, red arrow, overlays, watermarks, picture borders or collage.'
for fn,content in [('refs',refs),('prompts',prompts)]:
    (out/(fn+'.json')).write_text(json.dumps(content,ensure_ascii=False,indent=2),encoding='utf8')
