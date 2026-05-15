# from stable_baselines3 import PPO
from sb3_contrib import MaskablePPO
from sb3_contrib.common.wrappers import ActionMasker
from gen.genenv import LevelGenEnv
# import gymnasium as gym, random

def main():
    env = LevelGenEnv()
    am = ActionMasker(env, lambda env:env.action_masks())
    model = MaskablePPO("MlpPolicy", am)
    # model = MaskablePPO.load("gen/models/model")
    model.learn(total_timesteps=100000, progress_bar=True)
    model.save("gen/models/model")

if __name__=="__main__": 
    # import cProfile,pstats#; cProfile.run("main()",sort="tottime",)
    # profiler = cProfile.Profile()
    # profiler.enable()
    main()
    # profiler.disable()
    # stats = pstats.Stats(profiler)
    # stats.sort_stats('cumulative')
    # stats.print_stats(100)