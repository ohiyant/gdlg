import random,pandas as pd
# from audio.gdaudio import detect_onsets
from final_v3 import DATASET_CLASSES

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

def make_short_double_clicks(*tlist):
    # return sum([[t, t+0.01] for t in tlist], [])
    return sum(([(t,t+0.01),(t+0.2,t+0.21)] for t in tlist), [])

def rand_instrument():
    return random.choice(DATASET_CLASSES)

def rand_intensity():
    return random.uniform(0,15)

def rand_pitch():
    return random.uniform(0,2000)

def generate_random_seds():
    bpm = random.randint(70,120)
    duration = random.uniform(10,30)
    onsets = make_random_separated_clicks(duration)
    return makeRandomSoundDataFromOnsets(onsets)

def makeRandomSoundDataFromOnsets(onsets):
    seds = []
    for onset in onsets:
        instrument_label = rand_instrument()
        intensity_db = rand_intensity()
        pitch_hz = rand_pitch()
        seds += [{
            "timestamp": onset,
            "instrument": instrument_label,
            "intensity":  intensity_db,
            "pitch_hz":   pitch_hz,
        }]
    return pd.DataFrame(seds)

    

def generate_random_parts():
    return []