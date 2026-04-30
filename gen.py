from gen.genenv import LevelGenEnv
from gen.gdplayer_est import GDPlayerEstimate, PlayerStateChange
from game.gdlevel import GDLevel
from game.gdLLEditor import GDLLEditor
from game import vals
from gen import audio_data as ad
import simulator as sim
import final_v3

# from stable_baselines3 import PPO
from sb3_contrib import MaskablePPO
from sb3_contrib.common.wrappers import ActionMasker
import random, numpy as np, copy, pandas as pd


TIMING = 0.1

def generate_level(filename, song_id:int, duration:float=None, gamemode_changes=None, speed_changes=None, sounds_df=None, show_actions:bool=False, start_y:float=200.0,):
    print("processing audio...")
    if sounds_df is None: 
        sounds_df = final_v3.process_sounds(filename,duration)

        # sounds_df = ad.makeRandomSoundDataFromOnsets()
    
    if not gamemode_changes or not speed_changes:
        GAMEMODES = ["cube","ball","ufo","spider"]
        SPEEDS = ["0.5x","1x","2x","3x","4x"]

        parts_df = final_v3.process_parts(filename,duration)
        
        if not gamemode_changes:
            gamemode_changes = []
            for i,part in parts_df.iterrows():
                if i==0:
                    gamemode_changes += [(0,"cube")]
                    continue
                start,end,label = part["start"], part["end"], part["label"]
                valid_gamemodes = GAMEMODES[:]
                if gamemode_changes:
                    valid_gamemodes.remove(gamemode_changes[-1][1])
                gamemode = random.choice(valid_gamemodes)
                gamemode_changes += [(start, gamemode)]
        
        if not speed_changes:
            speed_changes = []
            for i,part in parts_df.iterrows():
                start,end,label = part["start"], part["end"], part["label"]
                valid_speeds = SPEEDS[:]
                if speed_changes:
                    valid_speeds.remove(speed_changes[-1][1])
                speed = random.choice(valid_speeds)
                speed_changes += [(start, speed)]
    
    start_level = GDLevel(
        start_y = start_y,
        song_id = song_id,
        # start_gamemode = start_gamemode,
        # start_speed = start_speed,
        gamemode_changes = gamemode_changes,
        speed_changes = speed_changes,
    )
    start_level.add_object_from_level(2899, -0.5, start_level.start_y, "155,2,36,1,165,1,20,2")

    sounds_df = sounds_df[sounds_df["timestamp"]>0.3]
    # seds,spds = ad.generate_random_seds(), ad.generate_random_parts()
    intensities = sounds_df["intensity"]
    print(f"\naverage of intensities: {np.average(intensities)}")
    
    print("generating level...")
    amenv = LevelGenEnv(start_level, sounds_df)
    am = ActionMasker(amenv, lambda env:env.action_masks())
    model = MaskablePPO.load("gen/models/model")
    
    obs,info = am.reset()
    total_rwd = 0
    term = False
    while True:
        action,states = model.predict(obs, 
                                      action_masks=am.action_masks())
        if show_actions and not term: 
            print(f"\rt={am.env.player.t:.5f}: player at ({am.env.player.x:.3f}, {am.env.player.y:.3f}); {am.env.actions[action].__class__.__name__}" + " "*20, end="")
        obs,rwd,term,trunc,info = am.step(action)
        total_rwd += rwd
        if term or trunc: break
    # print(f"total rwd: {total_rwd}")

    place_spikes(am.env)

    n_jump = 0
    total_dvy = 0
    for sc in am.env.player.state_changes:
        if sc.isJump:
            n_jump += 1
            total_dvy += abs(sc.dvy)
    avg_dvy = total_dvy/n_jump
    print(f"n_jump = {n_jump}, len(sounds_df) = {len(sounds_df)}")
    print(f"avg_dvy = {avg_dvy}")
    return am.env

def place_spikes(env:LevelGenEnv, TIMING=None):
    player = env.player
    level = env.level
    
    print("\nplacing spikes...")
    for i,sc in enumerate(player.state_changes):
        if not sc.isInput: continue

        elif sc.player.gamemode == "wave":
            sc_next = player.state_changes[i+1]
            dtunc = sc_next.t - sc.t
            wavePlaceSlopesForInput(level, sc, dtunc)

        else:
            sc_prev = player.state_changes[i-1]
            t_click = sc.player.t
            t_prev = sc_prev.player.t
            

            # place spike before
            t_before = t_click - TIMING/2
            dt_before = t_before-t_prev
            placeSpikeForInput(level, dt_before, sc, sc_prev, True)
            t_after = t_click + TIMING/2
            dt_after = t_after-t_prev
            placeSpikeForInput(level, dt_after, sc, sc_prev, False)

def wavePlaceSlopesForInput(level:GDLevel, sc:PlayerStateChange, dtunc:float):
    vx = sc.vx
    vy = sc.vy
    dx = sc.x + vx*dtunc
    if vx == abs(vy):
        if dx > 1:
            start_slope_x = sc.x + 0.5
            start_slope_y = sc.y + 0.5
            level.add_object_from_level(289, start_slope_x, start_slope_y, "6,")

    else:
        print("not 45 degree angle")

def placeSlopePair(level:GDLevel, x,y,vx,vy,)
    

def placeSpikeForInput(level, dt, sc, sc_prev, isEarly:bool):
    if dt>0:
        if sc.dy != 0:
            pass
        else:
            real_player = sc_prev.player
            temp_player = copy.copy(real_player)
            temp_player.move_t(dt)
            temp_player.setTrajFromStateChange(sc)
            temp_player.move_t(0.1)

            spike_helper(level, real_player, temp_player, isEarly)
        

def spike_helper(level:GDLevel, real_player:GDPlayerEstimate, temp_player:GDPlayerEstimate, isEarly:bool):
    if isEarly: corner = (-1,1) if temp_player.vy>0 else (-1,-1)
    else: corner = (1,-1) if temp_player.vy>0 else (1,1)

    sw,sh = 0.2,0.4
    cornerh, cornerv = corner
    sx = temp_player.x + cornerh * (temp_player.width/2 + sw/2)
    sy = temp_player.y + cornerv * (temp_player.width/2 + sh/2)
    
    _,rpy = real_player.calcXYAtT(temp_player.t)
    spikeIsOnWrongSideOfPath = (sy-rpy) * cornerv < 0
    if spikeIsOnWrongSideOfPath: return
    
    spikeIsTouchingPath = real_player.hitboxInPath((sx,sy,sw,sh))
    if spikeIsTouchingPath:
        # if cornerh==1: return
        temp_player.move_t(0.05)
        spike_helper(level, real_player, temp_player, isEarly)
    else:
        rotation = 0 if cornerv==-1 else 180
        print(f"isEarly={isEarly} spike at {float(sx)},{float(sy)} corner={corner}")
        level.add_spike(sx,sy, rotation=rotation)

# def place_corner_spike(level:GDLevel, player:GDPlayerEstimate, corner:tuple):
#     for x in corner: assert x in [-1,0,1]
#     sw,sh = 0.2,0.4
#     cornerh, cornerv = corner
#     sx = player.x + cornerh * (player.width/2 + sw/2)
#     sy = player.y + cornerv * (player.width/2 + sh/2)
    
#     level.add_spike(sx,sy, rotation=0 if cornerv==-1 else 180)



def preprocess_onsets(onsets):
    new_onsets = []
    for o in onsets:
        if o < 0.3: continue
        # if len(new_onsets)>= 1 and o-new_onsets[-1] < 0.05: continue
        # if len(new_onsets)>= 2 and o-new_onsets[-2] < 0.2: continue
        new_onsets += [o]
    # print(f"preprocessed onsets: {new_onsets}")
    # quit()
    return new_onsets
            

def inject_env(env, path):
    with open("tracker.txt") as f:
        nextI = int(f.read())
    with open("tracker.txt", "w") as f:
        f.write(f"{nextI+1}")

    gdlle = GDLLEditor(path)
    env.level.name = f"ppw {nextI}"
    for t in np.arange(0, env.player.t+2, 1/60): # MARK PATH
        x,y = env.player.calcXYAtT(t)
        env.level.add_object_from_level(211, x, y, '155,2,32,0.1,20,1')
    gdlle.inject_level(env.level)

def show_pygame(env:LevelGenEnv):
    test_inputs = env.ONSETS
    input_pos = [env.player.calcXYAtT(tp) for tp in test_inputs]
    path = [env.player.calcXYAtT(t) for t in np.arange(0, test_inputs[-1]+1, 1/240)]
    sim.show_level_with_pygame(env.level,input_pos=input_pos, path=path)

if __name__ == "__main__":
    # inputs = [0.5,1,2,3,4,5]
    # sounds = [{"timestamp":t,"instrument":"piano","intensity":1.5,"pitch_hz":10} for t in inputs]
    # sounds_df = pd.DataFrame(sounds)
    env = generate_level(
        filename="fightman.mp3", 
        song_id=127,
        show_actions=True, 
        duration=15, 
        gamemode_changes=[(0,"wave")],
        speed_changes=[(0,"2x")],
        # sounds_df=sounds_df
    )
    print("running pygame..."); show_pygame(env)
    print("injecting level..."); inject_env(env, r"C:\Users\yihao\AppData\Local\GeometryDash\CCLocalLevels.dat")
