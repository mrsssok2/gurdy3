"""Faster gait v1 training changes (prerequisite 3): all off by default; reward terms, command limits / curriculum, arm DR, load inputs,
widening a trained policy without changing its outputs. rl image."""
import os
import sys

import numpy as np
import pytest

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HERE)
from envs import reward as R  # noqa: E402
from envs.gurdy_env import GurdyEnv  # noqa: E402
from train import load_cfg  # noqa: E402

SPEED = load_cfg(os.path.join(HERE, "configs", "speed_v1.yaml"))


def env(**kw):
    cfg = {"obs_mode": "asym", **kw}
    return GurdyEnv(cfg)


def test_reward_terms_pure():
    cfg = {**R.DEFAULTS}
    assert R.air_time_target(cfg, (0.25, 0, 0)) == cfg["air_time_target"]              # gain 0: fixed
    cfg["air_time_speed_gain"] = 0.5
    assert R.air_time_target(cfg, (0.25, 0, 0)) == pytest.approx(0.2 * (1 + 0.5 * (0.25 / 0.15 - 1)))
    assert R.air_time_target(cfg, (0.10, 0, 0.9)) == 0.2
    assert R.energy_per_metre([2.0, -1.0], [1.0, 2.0], 0.01, 10.0, 0.05) == pytest.approx(4.0 / (10 * 0.05))
    assert R.joint_speed_excess([5.0, -6.0, 7.4], 5.4) == pytest.approx(0.36 + 4.0)
    assert R.saturation_share([1.0, 0.98, 0.5], [1.0, 1.0, 1.0], 0.98) == pytest.approx(2 / 3)
    for k in ("energy_per_m", "joint_speed", "saturation"):
        assert R.DEFAULTS["weights"][k] == 0.0 and k in R.PENALTY_TERMS


def test_defaults_leave_the_env_as_before():
    e = env()
    assert e.observation_space["policy"].shape == (195,) and e.observation_space["privileged"].shape == (17,)
    assert e.cmd_scale == 1.0 and not len(e.arm_ids)
    o, _ = e.reset(seed=1)
    assert o["policy"].shape == (195,)


def test_command_limits_and_curriculum():
    e = env(command_limits=[0.25, 0.15, 0.9], command_curriculum={"start": 0.6, "step": 0.05, "err_up": 0.35, "err_down": 0.6},
            zero_command_prob=0.0)
    e.reset(seed=0)
    cs = np.array([e._sample_raw_command() for _ in range(300)])
    assert np.all(np.abs(cs) <= np.array([0.25, 0.15, 0.9]) * 0.6 + 1e-9) and np.abs(cs[:, 0]).max() > 0.12
    e.fixed_command = False
    e._update_cmd_curriculum(False, 0.2); assert e.cmd_scale == pytest.approx(0.65)
    e._update_cmd_curriculum(True, 0.2); assert e.cmd_scale == pytest.approx(0.6)       # fall: down, never below start
    for _ in range(20):
        e._update_cmd_curriculum(False, 0.1)
    assert e.cmd_scale == 1.0
    e.fixed_command = True; e._update_cmd_curriculum(True, 0.9); assert e.cmd_scale == 1.0   # eval: frozen


def test_arm_dr_needs_the_arm_bodies():
    with pytest.raises(ValueError):
        env(arm_dr={"p_arm": 0.5})


def test_arm_dr_on_off_payload_and_inputs():
    dr = {**SPEED["env"]["domain_randomization"], "enabled": True}
    e = env(arm_load={"pose": "folded", "payload_kg": 0.0, "payload_body": True}, arm_dr={"p_arm": 0.5, "payload_kg": [0.1, 0.35], "payload_p": 1.0, "com_z": 0.02},
            load_inputs=True, domain_randomization=dr)
    assert e.observation_space["policy"].shape == (197,) and e.observation_space["privileged"].shape == (20,)
    seen = set()
    m0 = None
    for s in range(30):
        o, _ = e.reset(seed=s)
        arm, kg = o["policy"][-2:]
        seen.add(bool(arm))
        total_arm = float(np.sum(e.model.body_mass[e.arm_ids]))
        if arm:
            assert 0.1 <= kg <= 0.35 and total_arm == pytest.approx(float(np.sum(e.arm_mass0)) - 1e-6 + kg, rel=1e-6)
            assert o["privileged"][-3:][0] == 1.0 and abs(o["privileged"][-1]) <= 0.02
            m0 = m0 or total_arm
        else:
            assert kg == 0 and total_arm < 1e-6
    assert seen == {True, False}


def test_eval_uses_arm_load_not_dr():
    e = env(arm_load={"pose": "folded", "payload_kg": 0.08}, arm_dr={"p_arm": 0.0}, load_inputs=True,
            domain_randomization={"enabled": False})
    o, _ = e.reset(seed=3)
    assert list(o["policy"][-2:]) == pytest.approx([1.0, 0.08])
    assert e.model.body_mass[e.payload_id] == pytest.approx(0.08)


def test_widen_inputs_keeps_outputs():
    import torch
    from stable_baselines3 import PPO

    from policies import AsymmetricActorCriticPolicy, widen_inputs
    small, big = env(), env(arm_load={"pose": "folded", "payload_kg": 0.0}, load_inputs=True)
    kw = dict(policy_kwargs=dict(net_arch=dict(pi=[32, 32], vf=[32, 32])), device="cpu", n_steps=8, batch_size=8)
    old, new = PPO(AsymmetricActorCriticPolicy, small, **kw), PPO(AsymmetricActorCriticPolicy, big, **kw)
    widen_inputs(new.policy, old.policy, 195, 197, 17, 20)
    g = torch.Generator().manual_seed(0)
    pi, pr = torch.randn(5, 195, generator=g), torch.randn(5, 17, generator=g)
    o_old = {"policy": pi, "privileged": pr}
    o_new = {"policy": torch.cat([pi, torch.randn(5, 2, generator=g)], 1), "privileged": torch.cat([pr, torch.randn(5, 3, generator=g)], 1)}
    with torch.no_grad():
        a0, a1 = old.policy.get_distribution(o_old).distribution.mean, new.policy.get_distribution(o_new).distribution.mean
        v0, v1 = old.policy.predict_values(o_old), new.policy.predict_values(o_new)
    assert torch.allclose(a0, a1, atol=1e-6) and torch.allclose(v0, v1, atol=1e-5)


def test_speed_config_builds_and_steps():
    e = GurdyEnv(SPEED["env"], reward_config=SPEED["reward"])
    o, _ = e.reset(seed=0)
    o, r, term, trunc, info = e.step(np.zeros(18, np.float32))
    assert o["policy"].shape == (197,) and np.isfinite(r) and "energy_per_m" in info["reward_terms"] and info["cmd_scale"] == 0.6
