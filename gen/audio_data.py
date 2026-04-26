import random,pandas as pd
# from audio.gdaudio import detect_onsets
from ed.final_v3 import DATASET_CLASSES

def make_random_separated_clicks(duration:float, max_dt=1.2):
    test_inputs = []
    while True:
        rand_dt = 1/random.uniform(1/max_dt, 1/0.1)
        if test_inputs:
            t = rand_dt + test_inputs[-1]
        else: t = rand_dt
        
        if t > duration: break
        # test_inputs += [(t,t+0.01)]
        test_inputs += [t]
    return test_inputs

def make_random_clicks(duration:float, n_clicks:int):
    test_inputs = []
    for _ in range(n_clicks):
        t = random.uniform(0,duration)
        test_inputs += [t]
    return sorted(test_inputs)

# def make_short_clicks(*tlist):
#     # return sum([[t, t+0.01] for t in tlist], [])
#     return [(t,t+0.01) for t in tlist]

def make_short_double_clicks(*tlist):
    # return sum([[t, t+0.01] for t in tlist], [])
    return sum(([(t,t+0.01),(t+0.2,t+0.21)] for t in tlist), [])

# def onsets_of(path:str, t_limit:float=None):
#     onsets = detect_onsets(path, duration=t_limit)
#     # return sum([[t,t+0.01] for t in onsets], [])
#     # if t_limit is not None:
#     #     return[(t,t+0.01) for t in onsets if t < t_limit]
#     # return [(t,t+0.01) for t in onsets]
#     return [*onsets]


def generate_random_seds():
    bpm = random.randint(70,120)
    duration = random.uniform(10,30)
    onsets = make_random_separated_clicks(duration)
    seds = []
    for onset in onsets:
        instrument_label = random.choice(DATASET_CLASSES)
        intensity_db = random.uniform(-3,0)
        pitch_hz = random.uniform(0,2000)
        seds += [{
            "timestamp": onset,
            "instrument": instrument_label,
            "intensity":  float(intensity_db),
            "pitch_hz":   pitch_hz,
        }]
    return pd.DataFrame(seds)
    

def generate_random_parts():
    return []