"""Optional Gymnasium / Stable-Baselines3 bridge; no environment is started implicitly."""
from __future__ import annotations


def make_environment(env_id: str, *, render_mode=None, **kwargs):
    import gymnasium as gym
    return gym.make(env_id, render_mode=render_mode, **kwargs)


def create_agent(algorithm: str, env, *, policy: str = "MlpPolicy", params=None):
    from stable_baselines3 import A2C, DQN, PPO, SAC, TD3
    classes = {"a2c": A2C, "dqn": DQN, "ppo": PPO, "sac": SAC, "td3": TD3}
    if algorithm.lower() not in classes:
        raise ValueError(f"unsupported SB3 algorithm: {algorithm}")
    return classes[algorithm.lower()](policy, env, **dict(params or {}))
