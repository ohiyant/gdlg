from gen.genenv import LevelGenEnv
from gen.gdplayer_est import GDPlayerEstimate
from game.gdlevel import GDLevel
from game.gdLLEditor import GDLLEditor
from gen import audio_data as ad
from audio import gdaudio
import simulator as sim

# from stable_baselines3 import PPO
from sb3_contrib import MaskablePPO
from sb3_contrib.common.wrappers import ActionMasker
import random, numpy as np
import copy

def generate_level(test_inputs, start_level:GDLevel=None, show_actions:bool=False):
    test_inputs = preprocess_onsets(test_inputs)
    amenv = LevelGenEnv(test_inputs, start_level)
    am = ActionMasker(amenv, lambda env:env.action_masks())
    model = MaskablePPO.load("gen/models/model")
    
    obs,info = am.reset()
    total_rwd = 0
    term = False
    while True:
        action,states = model.predict(obs, 
                                      action_masks=am.action_masks())
        if show_actions and not term: 
            print(f"t={am.env.player.t:.5f}: player at ({am.env.player.x:.3f}, {am.env.player.y:.3f}); {am.env.actions[action].__class__.__name__}")
            print()
            # print(f"{amenv.inputs_left}")
        obs,rwd,term,trunc,info = am.step(action)
        total_rwd += rwd
        if term or trunc: break
    # print(f"total rwd: {total_rwd}")

    place_spikes(am.env)
    return am.env

def place_spikes(env:LevelGenEnv, timing=None):
    timing = 0.05
    player = env.player
    level = env.level
    
    print("\n\nplacing spikes...")
    for i,sc in enumerate(player.state_changes):
        if not sc.isInput: continue
        sc_prev = player.state_changes[i-1]
        t_click = sc.player.t
        t_prev = sc_prev.player.t
        

        # place spike before
        t_before = t_click - timing/2
        dt_before = t_before-t_prev
        placeSpikeForInput(level, dt_before, sc, sc_prev, True)
        # if dt_before>0:
        #     temp_player = copy.copy(sc_prev.player)
        #     # print(f"sc.player.t = {sc.player.t}")
        #     # print(f"sc.player at {sc.player.t}, {sc.player.x}, {sc.player.y}")
        #     # print(f"temp_player.t = {temp_player.t}")
        #     # print(f"temp_player at {temp_player.t}, {temp_player.x}, {temp_player.y}")
        #     temp_player.move_t(dt_before)
        #     # print(f"move_t({dt_before})\ntemp_player.t = {temp_player.t}")
        #     temp_player.setTrajFromStateChange(sc)
        #     # print(f"temp_player at {temp_player.t}, {temp_player.x}, {temp_player.y}")
            
        #     # spike_hitbox = None
        #     # while spike_hitbox is None or temp_player.hitboxInPath(sx,sy)
        #     temp_player.move_t(0.05)
        #     corner = (-1,1) if temp_player.vy>0 else (-1,-1)
        #     place_corner_spike(level, temp_player, corner)
                # print()


        # place spike after
        # sc_prev_player = copy.copy(sc_prev.player)
        t_after = t_click + timing/2
        dt_after = t_after-t_prev
        placeSpikeForInput(level, dt_after, sc, sc_prev, False)

        # if dt_after>0:
        #     temp_player = copy.copy(sc_prev.player)
        #     temp_player.move_t(dt_after)
        #     temp_player.setTrajFromStateChange(sc)
        #     temp_player.move_t(0.05)
        #     corner = (1,-1) if temp_player.vy>0 else (1,1)
        #     place_corner_spike(level, temp_player, corner)




        # place_corner_spike(level, sc.x, sc.y, sc.width, sc.width, (-1,-1))

def placeSpikeForInput(level, dt, sc, sc_prev, isEarly:bool):
    if dt>0:
        temp_player = copy.copy(sc_prev.player)
        temp_player.move_t(dt)
        temp_player.setTrajFromStateChange(sc)

        spike_helper(level, temp_player, isEarly)
        
        # if temp_player.hitboxInPath((sx,sy,sw,sh)):
        #     spike_helper(level, )

def spike_helper(level:GDLevel, temp_player:GDPlayerEstimate, isEarly:bool):
    if isEarly: corner = (-1,1) if temp_player.vy>0 else (-1,-1)
    else: corner = (1,-1) if temp_player.vy>0 else (1,1)
    temp_player.move_t(0.05)

    sw,sh = 0.2,0.4
    cornerh, cornerv = corner
    sx = temp_player.x + cornerh * (temp_player.width/2 + sw/2)
    sy = temp_player.y + cornerv * (temp_player.width/2 + sh/2)

    if temp_player.hitboxInPath((sx,sy,sw,sh)):
        spike_helper(level, temp_player, isEarly)
        # print("askdfjalksdfhj")
    else:
        level.add_spike(sx,sy, rotation=0 if cornerv==-1 else 180)

def place_corner_spike(level:GDLevel, player:GDPlayerEstimate, corner:tuple):
    for x in corner: assert x in [-1,0,1]
    sw,sh = 0.2,0.4
    cornerh, cornerv = corner
    sx = player.x + cornerh * (player.width/2 + sw/2)
    sy = player.y + cornerv * (player.width/2 + sh/2)
    
    level.add_spike(sx,sy, rotation=0 if cornerv==-1 else 180)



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
            

def inject_env(env):
    with open("tracker.txt") as f:
        nextI = int(f.read())
    with open("tracker.txt", "w") as f:
        f.write(f"{nextI+1}")

    gdlle = GDLLEditor(r"/Users/lugubriousgoober/Library/Application Support/GeometryDash/CCLocalLevels.dat")
    env.level.name = f"ppw {nextI}"
    for t in np.arange(0, env.player.t+2, 1/60): # MARK PATH
        x,y = env.player.calcXYAtT(t)
        env.level.add_object_from_level(211, x, y, '155,2,32,0.1,20,1')
    gdlle.inject_level(env.level)

def show_pygame(env, test_inputs):
    input_pos = [env.player.calcXYAtT(tp) for tp in test_inputs]
    path = [env.player.calcXYAtT(t) for t in np.arange(0, test_inputs[-1]+1, 1/240)]
    sim.show_level_with_pygame(env.level,input_pos=input_pos, path=path)

if __name__ == "__main__":
    #test_inputs = ad.make_random_separated_clicks(30, max_dt=2)
    test_inputs = ad.detect_onsets("audio/HH.mp3")
    start_level = GDLevel(
        start_y=200, 
        song_id=9345,
        start_gamemode="cube",
        start_speed="3x",
        # gamemode_changes=[(10,"ship"), (20,"ball")]
    )
    start_level.add_object_from_level(2899, -0.5, start_level.start_y, "155,2,36,1,165,1,20,2")

    
    print("generating..."); env = generate_level(test_inputs, start_level, show_actions=True)    
    print("running pygame..."); show_pygame(env, test_inputs)
    print("injecting level..."); inject_env(env)
