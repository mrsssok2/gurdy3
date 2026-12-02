"""MJCF option: the folded arm (+ payload at the grasp centre) as WELDED bodies on base_link (speed_v1 'loads'; faster gait v1).
Default (arm_load None) must be byte-identical to the old model."""
import mujoco
import numpy as np
import pytest

from gurdy_core import arm as A
from sim_mujoco.mjcf import build_mjcf


def _model(**kw):
    return mujoco.MjModel.from_xml_string(build_mjcf(**kw))


def test_default_unchanged():
    assert build_mjcf() == build_mjcf(arm_load=None)
    assert "arm_" not in build_mjcf()


@pytest.mark.parametrize("payload", [0.0, 0.08])
def test_folded_arm_mass_com_and_no_new_dofs(payload):
    m0, m1 = _model(), _model(arm_load={"pose": "folded", "payload_kg": payload})
    assert (m1.nq, m1.nv, m1.nu) == (m0.nq, m0.nv, m0.nu)                   # welded: no joints, no actuators
    a = A.load_arm()
    pts = A.arm_point_masses(a, a.poses["folded"], payload)
    madd, cadd = A.com(pts)
    assert abs((m1.body_subtreemass[1] - m0.body_subtreemass[1]) - madd) < 1e-9
    d0, d1 = mujoco.MjData(m0), mujoco.MjData(m1)
    mujoco.mj_resetDataKeyframe(m0, d0, 0)
    mujoco.mj_resetDataKeyframe(m1, d1, 0)
    mujoco.mj_forward(m0, d0)
    mujoco.mj_forward(m1, d1)
    b = mujoco.mj_name2id(m1, mujoco.mjtObj.mjOBJ_BODY, "base_link")
    M0, M1 = m0.body_subtreemass[b], m1.body_subtreemass[b]
    base = d1.xpos[b]
    expect = (M0 * (d0.subtree_com[b] - d0.xpos[b]) + madd * cadd) / M1
    assert np.allclose(d1.subtree_com[b] - base, expect, atol=1e-6)
    names = [mujoco.mj_id2name(m1, mujoco.mjtObj.mjOBJ_BODY, i) for i in range(m1.nbody)]
    arm = [n for n in names if n.startswith("arm_")]
    assert len(arm) == len(pts) and all(m1.body_jntnum[names.index(n)] == 0 for n in arm)
    assert all(m1.body_parentid[names.index(n)] == b for n in arm)


def test_bad_pose():
    with pytest.raises(KeyError):
        build_mjcf(arm_load={"pose": "nope"})
