# quick diagnostic - paste into a python -c "..." or a scratch script
from rl.datacenter_env import GreenSchedEnv
env = GreenSchedEnv(num_servers=5, jobs_per_episode=10, seed=1)
obs, info = env.reset()
for _ in range(10):
    action = env.action_space.sample()
    obs, reward, term, trunc, info = env.step(action)
    print(f"reward={reward:.3f}  info={info}")