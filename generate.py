from gen.genenv import LevelGenEnv
from gen.gdplayer_est import GDPlayerEstimate, PlayerStateChange
from gen.gdlevel import GDLevel
from gen.gdLLEditor import GDLLEditor
from gen import vals
from gen import random_audio_data as ad
import misc.simulator as sim
import gen.final_v3 as final_v3

# from stable_baselines3 import PPO
from sb3_contrib import MaskablePPO
from sb3_contrib.common.wrappers import ActionMasker
import random, numpy as np, copy, pandas as pd


TIMING = 0.2

# def get_model():
#     global _ppo_model
#     if _ppo_model is None:
#         _ppo_model = MaskablePPO.load("gen/models/model")
#     return _ppo_model

def generate_level(filepath, song_id:int, duration:float=None, song_offset:float=0, gamemode_changes=None, speed_changes=None, sounds_df=None, show_actions:bool=False, start_y:float=200.0, start_gamemode:str=None, callback=None):
    if sounds_df is None: 
        if callback: callback("Processing audio...")
        print(f"processing audio ({filepath})...")
        sounds_df = final_v3.process_sounds(filepath, song_offset, duration)
    
    GAMEMODES = ["cube","ball","spider","wave"]
    SPEEDS = ["0.5x","1x","2x","3x","4x"]

    # FIX: use `is None` instead of falsy check so empty lists are respected
    if gamemode_changes is None or speed_changes is None:
        parts_df = final_v3.process_parts(filepath,duration)
        print(f"Song parts: \n{parts_df}")
        
    if gamemode_changes is None:
        gamemode_changes = []
        for i,part in parts_df.iterrows():
            if start_gamemode is not None and i==0:
                gamemode_changes += [(0,start_gamemode)]
                continue
            start,end,label = part["start"], part["end"], part["label"]
            valid_gamemodes = GAMEMODES[:]
            if gamemode_changes:
                valid_gamemodes.remove(gamemode_changes[-1][1])
            gamemode = random.choice(valid_gamemodes)
            gamemode_changes += [(start, gamemode)]
    # print(parts_df); quit()
    if speed_changes is None:
        speed_changes = []
        bpm = final_v3.get_bpm(filepath)
        # bpm_speed = "slow" if bpm<90 else "medium" if bpm<120 else "high" if bpm<150 else "super high"
        if bpm<90: allowed_speeds = SPEEDS[:2]
        elif bpm<120: allowed_speeds = SPEEDS[:3]
        elif bpm<150: allowed_speeds = SPEEDS[1:4]
        else: allowed_speeds = SPEEDS[2:]

        for i,part in parts_df.iterrows():
            start,end,label = part["start"], part["end"], part["label"]
            if label != "transition":
                speed = allowed_speeds[["low","medium","high"].index(label)]
                speed_changes += [(start, speed)]
    
    start_level = GDLevel(
        start_y = start_y,
        song_id = song_id,
        gamemode_changes = gamemode_changes,
        speed_changes = speed_changes,
        song_offset=song_offset
    )
    # if song_offset is not None: 
        # start_level.song_offset = song_offset
    start_level.add_object_from_level(2899, -0.5, start_level.start_y, "155,2,36,1,165,1,20,2")

    sounds_df = sounds_df[sounds_df["timestamp"]>0.3]
    
    if callback: callback("Placing jumps...")
    print("\ngenerating level...")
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
            # print(f"t={am.env.player.t:.5f}: player at ({am.env.player.x:.3f}, {am.env.player.y:.3f}); {am.env.actions[action].__class__.__name__}" + " "*20)
        obs,rwd,term,trunc,info = am.step(action)
        total_rwd += rwd
        if term or trunc: break
    print(f"\ntotal rwd: {total_rwd}")

    if callback: callback("Placing spikes...")
    place_hazards(am.env, TIMING=TIMING)

    return am.env


def spikeIsOnWrongSideOfPath(player:GDPlayerEstimate, sx, sy, spike_direction):
    rpy = player.calcYAtX(sx)
    return (rpy-sy) * spike_direction < 0

def add_spike(level:GDLevel, spikes, player:GDPlayerEstimate, spike):
    if spike is None: 
        return
    sx,sy,srot = spike
    hitbox = sx,sy,0.2,0.4
    if player.hitboxTooCloseToPath(hitbox): 
        # print(f"spike {hitbox} too close to path")
        level.invalid_spikes += [hitbox]
        return
    sdir = 1 if srot==0 else -1
    if not spikeIsOnWrongSideOfPath(player,sx,sy,sdir):
        spikes += [spike]
    # else: print(f"spike {hitbox} on wrong side of path")

def place_hazards(env:LevelGenEnv, TIMING=None):
    player = env.player
    level = env.level
    all_spikes = []
    print("placing spikes...")

    for i,sc in enumerate(player.state_changes):
        if not sc.isInput: 
            # print(f"{sc} is not input")
            continue

        elif sc.player.gamemode == "wave": # slope
            if i+1==len(player.state_changes):
                dtunc = 0.5
            else:
                sc_next = player.state_changes[i+1]
                dtunc = sc_next.t - sc.t
            wavePlaceSlopesForInput(level, sc, dtunc)

        elif sc.dy != 0: # teleport
            # print(f"teleport: {sc}")
            dx = sc.width/2 + 0.1 + sc.vx*TIMING/2
            before_sx = sc.x-dx
            before_sy = sc.y
            before_rot = 180 if sc.dy>0 else 0

            after_sx = sc.x+dx
            after_sy = sc.y-sc.dy
            after_rot = 0 if sc.dy>0 else 180

            before_spike = (before_sx,before_sy,before_rot)
            after_spike = (after_sx,after_sy,after_rot)
            # lastClickX,_ = player.calcXYAtT(env.lastClickTime)
            # if before_sx>lastClickX:
            add_spike(level, all_spikes, player, before_spike)
            add_spike(level, all_spikes, player, after_spike)

        elif i>0: # 2 spikes
            # print(f"2 spikes: {sc}")
            sc_prev = player.state_changes[i-1]
            t_click = sc.player.t
            t_prev = sc_prev.player.t
            
            dt_before = t_click - TIMING/2 - t_prev
            # FIX: pass full player so spike_helper validates against the complete path
            result = placeSpikeForInput(level, dt_before, sc, sc_prev, True, player)
            if result is not None:
                all_spikes.append(result)

            dt_after = t_click + TIMING/2 - t_prev
            result = placeSpikeForInput(level, dt_after, sc, sc_prev, False, player)
            if result is not None:
                all_spikes.append(result)

    all_spikes = combine_close_spikes(all_spikes)
    for spike in all_spikes:
        x,y,rot = spike
        gsign = 1 if rot==0 else -1
        level.add_spike(x,y, rotation=rot)
        level.add_spike(x, y-gsign, rotation=rot+180)
        # level.place_pillar(x, y-gsign, gsign=gsign, top=True)

def combine_close_spikes(all_spikes):
    valid_spikes = set()
    invalid_spike_is = set()
    DIST_LIMIT = 1
    for i,(x1,y1,rot1) in enumerate(all_spikes[:-1]):
        if i in invalid_spike_is: continue
        close_spikes = []
        for j,(x2,y2,rot2) in enumerate(all_spikes[i+1:]):
            if i+j+1 in invalid_spike_is: continue
            if rot1==rot2 and ( (x2-x1)**2 + (y2-y1)**2 )**0.5 < DIST_LIMIT:
                invalid_spike_is |= {i+j+1}
                close_spikes += [[x2,y2]]
        if close_spikes:
            close_spikes += [[x1,y1]]
            close_spikes = np.array(close_spikes)
            avg_x = np.average(close_spikes[:,0])
            avg_y = np.average(close_spikes[:,1])
            valid_spikes |= {(avg_x,avg_y,rot1)}
        else:
            valid_spikes |= {(x1,y1,rot1)}
    
    return valid_spikes


def placeSpikeForInput(level:GDLevel, dt:float, sc:PlayerStateChange, sc_prev:PlayerStateChange, isEarly:bool, full_player:GDPlayerEstimate):
    if dt > 0:
        temp_player = copy.deepcopy(sc_prev.player)
        temp_player.move_t(dt)
        temp_player.setTrajFromStateChange(sc)
        temp_player.move_t(0.1)
        # temp_player.move_t(TIMING/2)

        return spike_helper(level, full_player, temp_player, isEarly)
        

def spike_helper(level:GDLevel, real_player:GDPlayerEstimate, temp_player:GDPlayerEstimate, isEarly:bool, recur_depth=0):
    if isEarly: corner = (-1,1) if temp_player.vy>0 else (-1,-1)
    else: corner = (1,-1) if temp_player.vy>0 else (1,1)

    sw,sh = 0.2,0.4
    cornerh, cornerv = corner
    sx = temp_player.x + cornerh * (temp_player.width/2 + sw/2)
    sy = temp_player.y + cornerv * (temp_player.width/2 + sh/2)
    
    max_t = real_player.state_changes[-1].t
    clamp_t = min(temp_player.t, max_t)
    _,rpy = real_player.calcXYAtT(clamp_t)

    spikeIsOnWrongSideOfPath = (sy-rpy) * cornerv < 0
    if spikeIsOnWrongSideOfPath: return
    
    spike_hitbox = (sx,sy,sw,sh)
    # print(f"rpy = {rpy}")
    spikeIsTooCloseToPath = real_player.hitboxTooCloseToPath(spike_hitbox)

    if spikeIsTooCloseToPath: 
        # print(f"spike {spike_hitbox} too close to path")
        if recur_depth > 25: 
            level.invalid_spikes += [spike_hitbox]
            return
        temp_player.move_t(0.05)
        return spike_helper(level, real_player, temp_player, isEarly, recur_depth+1)
    else:
        rotation = 0 if cornerv==-1 else 180
        return sx,sy,rotation


def placeSlopePair(level:GDLevel, sc:PlayerStateChange, slope_dy, dx):
    vysign = -1 if sc.vy<0 else 1
    slope_x = sc.x + dx
    slope_y = sc.y + vysign*dx
    rot = 90 if sc.vy<0 else 0
    level.add_object_from_level(289, slope_x, slope_y-slope_dy, f"6,{rot}")
    level.add_object_from_level(289, slope_x, slope_y+slope_dy, f"6,{rot+180}")

def wavePlaceSlopesForInput(level:GDLevel, sc:PlayerStateChange, dtunc:float):
    dxunc = sc.vx*dtunc
    slope_dy = TIMING * abs(sc.vy)
    
    if dxunc > 1:
        placeSlopePair(level, sc, slope_dy,  0.5)
        placeSlopePair(level, sc, slope_dy,  dxunc-0.5)
        if dxunc > 2:
            for dx in np.arange(1.5, dxunc-0.5):
                placeSlopePair(level,sc,slope_dy, dx)
    else:
        rot = 90 if sc.vy<0 else 0
        vysign = -1 if sc.vy<0 else 1

        bottom_dx = 0.5 if vysign==-1 else dxunc-0.5
        bottom_slope_x = sc.x + bottom_dx
        bottom_slope_y = sc.y + vysign*bottom_dx
        level.add_object_from_level(289, bottom_slope_x, bottom_slope_y-slope_dy, f"6,{rot}")

        top_dx = 0.5 if vysign==1 else dxunc-0.5
        top_slope_x = sc.x + top_dx
        top_slope_y = sc.y + vysign*top_dx
        level.add_object_from_level(289, top_slope_x, top_slope_y+slope_dy, f"6,{rot+180}")


def preprocess_onsets(onsets):
    new_onsets = []
    for o in onsets:
        if o < 0.3: continue
        new_onsets += [o]
    return new_onsets
            

def inject_env(env, path):
    TRACKER_PATH = "misc/tracker.txt"
    with open(TRACKER_PATH) as f:
        nextI = int(f.read())
    with open(TRACKER_PATH, "w") as f:
        f.write(f"{nextI+1}")

    gdlle = GDLLEditor(path)
    env.level.name = f"ppw {nextI}"
    for t in np.arange(0, env.player.t+0.7, 1/60): # MARK PATH
        x,y = env.player.calcXYAtT(t)
        env.level.add_object_from_level(211, x, y, '155,2,32,0.1,20,1')
    gdlle.inject_level(env.level)

def show_pygame(env:LevelGenEnv):
    test_inputs = env.ONSETS
    input_pos = [env.player.calcXYAtT(tp) for tp in test_inputs]
    path = [env.player.calcXYAtT(t) for t in np.arange(0, test_inputs[-1]+1, 1/240)]
    sim.show_level_with_pygame(env.level,input_pos=input_pos, path=path)

if __name__ == "__main__":
    # sounds_df = ad.makeRandomSoundDataFromOnsets([1,2,3,3.2,3.3,4,5,6,7,8,9])
    # for _ in range(5):
    env = generate_level( 
        filepath="Music/77065.mp3", 
        song_id=77065,
        duration=45,
        gamemode_changes=[(0,"cube"), (8.8,"spider"), (27,"ball")],#, (45.5,"wave"), (64,"cube")],
        speed_changes=[(0,"1x"), (8.8,"2x"), (27,"3x")],#, (45.5,"1x")], #, (64,"0.5x")],
        # gamemode_changes=[(0,"cube")],
        # speed_changes=[(0,"1x")],
        show_actions=True, 
        # song_offset = 10,
        # start_gamemode="cube",
        # sounds_df=sounds_df
    )
    # print("running pygame..."); show_pygame(env)
    print("injecting level..."); inject_env(env, r"C:\Users\yihao\AppData\Local\GeometryDash\CCLocalLevels.dat")

"""
77065.mp3
2745.5819186951735
2665.557449386813

fightman.mp3
1791.0686035455424
2072.227954942743
2079.0871787567144


RANDOM

fightman.mp3
630.8101922642737
505.2824144165432
471.1508502567715
532.0207134928551
513.5984205823472

brutalismo.mp3
174.9899492779184
91.38165085379606
286.28351579951453
-24.557328295767284
140.15150576543246

kyouran.mp3
393.96641121527693
276.0421981715111
438.1619719912455
463.8896331886103
353.45670709199544


30000 STEPS

fightman.mp3
1093.457709551781
941.1079968043925
823.1690564120562
679.2749358282298
977.6006610518965

brutalismo.mp3
366.8203208430911
321.95254476492624
307.07633756673516
336.9340186703194
399.304722817957

kyouran.mp3
404.36761886071577
381.29518512297346
451.10827951358993
472.81796023552624
453.9073142546942


100000 STEPS

fightman.mp3
1244.3584557185825
1410.5773453393126
1223.3085364195622
1390.6209750802948
1508.6706454008258

brutalismo.mp3
222.34373435681272
277.69203716289326
474.40742630273877
381.14276619583194
407.72338514612767

kyouran.mp3
1031.0891621711048
887.5332355823191
855.8670761708228
899.3974409096422
1026.3768602855375

"""