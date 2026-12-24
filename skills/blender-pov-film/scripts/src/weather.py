"""Linear-light atmosphere and deterministic presets. No Blender dependency."""
import argparse
import json
import math
import os
from dataclasses import asdict, dataclass, replace
from pathlib import Path
import numpy as np

CONFIG = Path(__file__).resolve().parents[1] / 'weather.json'

@dataclass(frozen=True)
class Weather:
    preset: str
    fog: float = 0.0       # additional extinction per metre
    wind: float = 0.0      # crosswind, metres per scene second
    density: float = 1.0   # particle brightness multiplier
    seed: int = 2207

    def __post_init__(self):
        if self.preset not in ('snow','blizzard','rain','fog','wind','dawn','dusk','clear'):
            raise ValueError('Unknown weather preset')
        for name,lo,hi in [('fog',0,.25),('wind',-6,6),('density',0,4)]:
            v=getattr(self,name)
            if type(v) not in (float,int) or not math.isfinite(v) or not lo<=v<=hi:
                raise ValueError(f'{name} must be in [{lo}, {hi}]')
        if type(self.seed) is not int or not 0<=self.seed<2**32:
            raise ValueError('seed must be a uint32')

PRESETS = {w.preset:w for w in (
    Weather('snow'), Weather('blizzard',.056,-2.4,1.65,3982), Weather('rain',.024,1.6), Weather('fog',.076),
    Weather('wind',.004,-3.5), Weather('dawn',.031), Weather('dusk',.017), Weather('clear'))}

# Sun position and cast shadows in the EXR remain fixed. These are lighting looks.
# RGB attenuation, fog irradiance, warm forward scattering.
LOOKS = {
    'blizzard': ((.78,.90,1.06),(.43,.50,.58),.18),
    'rain': ((.46,.67,.94),(.19,.27,.36),.08),
    'fog': ((.84,.94,1.06),(.44,.51,.53),.14),
    'dawn': ((1.19,.88,.64),(.61,.36,.21),1.45),
    'dusk': ((.53,.365,.435),(.23,.125,.18),.68),
    'wind': ((1.08,1.,.84),(.53,.43,.28),.1),
}

def load(path=CONFIG):
    if not path.exists(): return PRESETS['snow']
    data=json.loads(path.read_text())
    if not isinstance(data,dict) or data.get('preset') not in PRESETS:
        raise ValueError('Invalid weather.json; select a preset again')
    return replace(PRESETS[data['preset']], **data)

def atmosphere(c, depth, rays, sun_cam, exposure, w):
    if w.fog==0 and w.preset not in LOOKS: return c
    att,sky,beam=LOOKS.get(w.preset,((1,1,1),(.4,.48,.55),.1))
    color=c*np.asarray(att,np.float32)
    if not w.fog: return color
    metres=np.maximum(depth-.4,0.)
    tau=np.exp(-metres*w.fog)[...,None]
    haze=np.asarray(sky,np.float32)
    if beam:
        mu=np.clip(rays @ np.asarray(sun_cam,np.float32),0.,1.)
        haze=haze+np.asarray((1.,.54,.25),np.float32)*(beam*mu**12)[...,None]
    return color*tau+(1.-tau)*haze*min(1.8,2.**float(exposure))

def main():
    p=argparse.ArgumentParser(description='Set post-only weather in this working copy')
    p.add_argument('preset', choices=[*PRESETS,'show'])
    for key in ('fog','wind','density','seed'):
        p.add_argument('--'+key,type=int if key=='seed' else float)
    args=vars(p.parse_args()); name=args.pop('preset')
    opts={k:v for k,v in args.items() if v is not None}
    if name=='show':
        if opts: p.error('show takes no overrides')
        print(json.dumps(asdict(load()),indent=2)); return
    if name not in ('snow','blizzard','rain','wind') and set(opts)-{'fog'}:
        p.error('Only snow, blizzard, rain and wind accept particle options')
    try: w=replace(PRESETS[name],**opts)
    except ValueError as error: p.error(str(error))
    tmp=CONFIG.with_suffix('.json.partial')
    tmp.write_text(json.dumps(asdict(w),indent=2)+'\n'); os.replace(tmp,CONFIG)
    print('Selected:',w)

if __name__=='__main__': main()