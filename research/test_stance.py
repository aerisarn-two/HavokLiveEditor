import unittest

import numpy as np

from stance import detect, error_grid, fit
from stance_live import settled, windows


class ContactTests(unittest.TestCase):
    def setUp(self):
        # A low foot retracts exactly 60 units/cycle; swing is twice as fast.
        t = np.linspace(0, 1, 25)
        y = np.where(t <= .5, 15-60*t, -15+60*(t-.5))
        z = np.where(t <= .5, 0, 12*np.sin(2*np.pi*(t-.5)))
        foot = np.stack((0*t, y, z), axis=1)
        self.xyz = np.stack([foot, np.vstack((foot[6:-1], foot[:7]))], axis=1)

    def test_seam_and_known_slip(self):
        left, right = detect(self.xyz, .18)
        self.assertEqual(left[0]["length"], .5)
        self.assertEqual(right[0]["start"], .75)
        self.assertEqual(right[0]["length"], .5)
        costs = error_grid(self.xyz, np.array([1., 1.5, 2.]), 40, .18)
        np.testing.assert_allclose(costs, [20, 0, 10], atol=1e-8)

    def test_no_contact_from_flat_or_broken_foot(self):
        for value in (0, np.nan):
            bad = self.xyz.copy()
            bad[:, 1, 2] = value
            self.assertIsNone(detect(bad, .18))
        self.xyz[-1, 1, 1] += 10
        self.assertIsNone(detect(self.xyz, .18))

    def test_two_steps_per_loop(self):
        double = np.concatenate((self.xyz[:-1], self.xyz))
        self.assertEqual([len(s) for s in detect(double, .18)], [2, 2])

    def test_clock_gaps_and_heading_wrap(self):
        rows, poses = [], {}
        for i in range(90):
            clips = [dict(binding=4, knot=x, playback=1) for x in (10, 30)]
            f = dict(step=i, graph=1, dt=.02, before=20, after=20, parameter=20, weight=.5,
                     local=i*.02 % 1, clips=clips, binding=4, output=dict(weight=.5), position=[0, i, 0])
            rows.append(dict(seq=i, enabled=True, effective=20, direction=.999999, state=0, frame=f, goal=20))
            poses[i] = dict(direct=3, projected=0)
        rows[30]["direction"] = .000001  # resolves to the next heading, not 0
        rows[55]["frame"]["step"] += 1
        poses[70]["direct"] = 1
        self.assertEqual([len(w) for w in windows(rows, poses, 3)], [30, 24, 1, 14, 19])
        rows[40]["frame"]["local"] += .2
        self.assertEqual([len(s) for s in settled(rows, 1)], [40, 49])

    def test_no_edit_on_mixed_binding_or_flat_response(self):
        a = dict(Weight=0, Duration=1, Animation="a", travel=[0, 40, 0])
        b = dict(a, Weight=100, Animation="b")
        rig = dict(ladders=[dict(Name="Forward", Synchronised=True, steps=[a, b])])
        states = [dict(Key=0, Records=[dict(Direction=0, Points=[
            dict(X=0, Y=0), dict(X=50, Y=40), dict(X=100, Y=80)])])]
        self.assertFalse(list(fit("DogProject", rig, states, {"a": None})))
        b["Animation"] = "a"
        self.assertFalse(list(fit("DogProject", rig, states, {"a": None})))


if __name__ == "__main__":
    unittest.main()
