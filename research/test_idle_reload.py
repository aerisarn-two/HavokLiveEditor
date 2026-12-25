"""Verify pose-only boundaries against the real, decompressed HorseProject Idle."""
import unittest

from idle_probe import changed, template, transforms
from idle_reload import validate


class IdleValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.reference, cls.offset = template()

    def test_allowed_pose(self):
        edited = changed(self.reference,self.offset,12)
        payload = validate(edited,self.reference,self.offset)
        self.assertEqual(len(payload),121*53*48)
        self.assertTrue((transforms(payload,0)[:,1,2]>124).all())

    def test_structure_and_incomplete_writes(self):
        ref = self.reference
        for invalid in (ref[:-1],ref+b"\0",bytes([ref[0]^1])+ref[1:],ref[:-1]+bytes([ref[-1]^1])):
            with self.assertRaises(RuntimeError):
                validate(invalid,ref,self.offset)

    def test_reject_bad_transforms(self):
        for track,lane,value in ((0,1,7),(1,0,float("nan")),(2,3,1),(3,7,5),(52,8,2)):
            with self.subTest(track=track,lane=lane):
                data = bytearray(self.reference)
                transforms(data,self.offset)[-1,track,lane] = value
                with self.assertRaises(RuntimeError):
                    validate(data,self.reference,self.offset)


if __name__=="__main__":
    unittest.main()
