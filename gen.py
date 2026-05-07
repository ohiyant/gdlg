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


TIMING = 0.2

def generate_level(filename, song_id:int, duration:float=None, gamemode_changes=None, speed_changes=None, sounds_df=None, show_actions:bool=False, start_y:float=200.0,):
    print(f"processing audio ({filename})...")
    if sounds_df is None: 
        sounds_df = final_v3.process_sounds(filename,duration)
    
    GAMEMODES = ["cube","ball","ufo","spider"]
    SPEEDS = ["0.5x","1x","2x","3x","4x"]

    if not gamemode_changes or not speed_changes:
        parts_df = final_v3.process_parts(filename,duration)
        
    if not gamemode_changes:
        gamemode_changes = []
        for i,part in parts_df.iterrows():
            if i==0:
                gamemode_changes += [(0,"spider")]
                continue
            start,end,label = part["start"], part["end"], part["label"]
            valid_gamemodes = GAMEMODES[:]
            if gamemode_changes:
                valid_gamemodes.remove(gamemode_changes[-1][1])
            gamemode = random.choice(valid_gamemodes)
            gamemode_changes += [(start, gamemode)]
    # print(parts_df); quit()
    if not speed_changes:
        speed_changes = []
        bpm = final_v3.get_bpm(filename)
        # bpm_speed = "slow" if bpm<90 else "medium" if bpm<120 else "high" if bpm<150 else "super high"
        if bpm<90: allowed_speeds = SPEEDS[:2]
        elif bpm<120: allowed_speeds = SPEEDS[:3]
        elif bpm<150: allowed_speeds = SPEEDS[1:4]
        else: allowed_speeds = SPEEDS[2:]

        for i,part in parts_df.iterrows():
            start,end,label = part["start"], part["end"], part["label"]
            # valid_speeds = allowed_speeds[:]
            # if speed_changes:
            #     valid_speeds.remove(speed_changes[-1][1])
            if label != "transition":
                speed = allowed_speeds[["low","medium","high"].index(label)]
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
    # intensities = sounds_df["intensity"]
    # print(f"\naverage of intensities: {np.average(intensities)}")
    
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
        obs,rwd,term,trunc,info = am.step(action)
        total_rwd += rwd
        if term or trunc: break
    print(f"\ntotal rwd: {total_rwd}")

    place_hazards(am.env, TIMING=TIMING)

    # n_jump = 0
    # total_dvy = 0
    # for sc in am.env.player.state_changes:
    #     if sc.isJump:
    #         n_jump += 1
    #         total_dvy += abs(sc.dvy)
    # avg_dvy = total_dvy/n_jump
    # print(f"n_jump = {n_jump}, len(sounds_df) = {len(sounds_df)}")
    # print(f"avg_dvy = {avg_dvy}")
    return am.env

def spikeIsOnWrongSideOfPath(player:GDPlayerEstimate, sx, sy, spike_direction):
    rpy = player.calcYAtX(sx)
    return (sy-rpy) * spike_direction < 0

def add_spike(spikes, player:GDPlayerEstimate, spike):
    if spike is None: 
        return
    sx,sy,srot = spike
    hitbox = sx,sy,0.2,0.4
    if player.hitboxInPath(hitbox): 
        return
    sdir = 1 if srot==0 else -1
    if not spikeIsOnWrongSideOfPath(player,sx,sy,sdir):
        spikes += [spike]

def place_hazards(env:LevelGenEnv, TIMING=None):
    player = env.player
    level = env.level
    all_spikes = []
    print("placing spikes...")

    for i,sc in enumerate(player.state_changes):
        if not sc.isInput: continue

        elif sc.player.gamemode == "wave":
            if i+1==len(player.state_changes):
                dtunc = 0.5
            else:
                sc_next = player.state_changes[i+1]
                dtunc = sc_next.t - sc.t
            wavePlaceSlopesForInput(level, sc, dtunc)

        elif sc.dy != 0:
            dx = sc.width/2 + 0.1 + sc.vx*TIMING/2
            before_sx = sc.x-dx
            before_sy = sc.y 
            before_rot = 180 if sc.dy>0 else 0
            before_spike = (before_sx,before_sy,before_rot)

            after_sx = sc.x+dx
            after_sy = sc.y-sc.dy
            after_rot = 0 if sc.dy>0 else 180
            after_spike = (after_sx,after_sy,after_rot)

            lastClickX,_ = player.calcXYAtT(env.lastClickTime)
            if before_sx>lastClickX:
                add_spike(all_spikes, player, before_spike)
            add_spike(all_spikes, player, after_spike)

            # before_hitbox = (before_sx, before_sy, 0.2,0.4)
            # print(sc.player.spider_teleports); print()
            # rpy = player.calcYAtX(before_sx)

            # if before_sx>lastClickX and not sc.player.hitboxInPath(before_hitbox):
            #     # isWrongSide = spikeIsOnWrongSideOfPath(player, before_sx, before_sy, before_rot)
            #     if not spikeIsOnWrongSideOfPath(player, before_sx, before_sy, before_rot):
            #         all_spikes += [(before_sx, before_sy, before_rot)]
            # after_hitbox = (after_sx, sc.y, 0.2,0.4)
            # if not sc.player.hitboxInPath(after_hitbox):
            #     # level.add_spike(afterSpikeX, sc.y, rotation=before_rot+180)
            #     isWrongSide = (sc.y-rpy) * -before_cornerv < 0
            #     if not isWrongSide: 
            #         all_spikes += [(after_sx, sc.y, before_rot+180)]

        else:
            sc_prev = player.state_changes[i-1]
            t_click = sc.player.t
            t_prev = sc_prev.player.t
            
            # t_before = t_click - TIMING/2
            dt_before = t_click - TIMING/2 - t_prev
            all_spikes += [placeSpikeForInput(level, dt_before, sc, sc_prev, True)]
            # t_after = t_click + TIMING/2
            dt_after = t_click + TIMING/2 - t_prev
            all_spikes += [placeSpikeForInput(level, dt_after, sc, sc_prev, False)]

    all_spikes = [*filter(lambda x:x is not None, all_spikes)]
    all_spikes = combine_close_spikes(all_spikes)
    for spike in all_spikes:
        if spike is None: continue
        x,y,rot = spike
        gsign = 1 if rot==0 else -1
        level.add_spike(x,y, rotation=rot)
        level.place_pillar(x, y-gsign, gsign=gsign, top=True)

def combine_close_spikes(all_spikes):
    valid_spikes = set()
    invalid_spike_is = set()
    DIST_LIMIT = 1
    # print(all_spikes)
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
            # print(close_spikes)
            avg_x = np.average(close_spikes[:,0])
            avg_y = np.average(close_spikes[:,1])
            # vals,counts = np.unique(close_spikes[:,2], return_counts=True)
            # rot_mode = vals[np.argmax(counts)]
            valid_spikes |= {(avg_x,avg_y,rot1)}
        else:
            valid_spikes |= {(x1,y1,rot1)}
    
    return valid_spikes


def placeSpikeForInput(level:GDLevel, dt:float, sc:PlayerStateChange, sc_prev:PlayerStateChange, isEarly:bool):
    if dt>0:
        real_player = sc_prev.player
        temp_player = copy.copy(real_player)
        temp_player.move_t(dt)
        temp_player.setTrajFromStateChange(sc)
        temp_player.move_t(0.1)

        return spike_helper(level, real_player, temp_player, isEarly)
        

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
        temp_player.move_t(0.05)
        return spike_helper(level, real_player, temp_player, isEarly)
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
        duration=30, 
        # gamemode_changes=[(0,"wave")],
        # speed_changes=[(0,"2x")],
        # sounds_df=sounds_df,
    )
    print("running pygame..."); show_pygame(env)
    print("injecting level..."); inject_env(env, r"C:\Users\yihao\AppData\Local\GeometryDash\CCLocalLevels.dat")
