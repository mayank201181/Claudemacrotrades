"""Synthetic cutoffs and public summaries for discovery publication checks."""
import pandas as pd

from audit_release import joint_prefixes
from joint_prefix import truncate


def test_both_observation_and_publication_cutoffs_apply():
    dates = pd.to_datetime(["1989-12-15", "1989-12-18", "1989-12-29", "1990-01-02"])
    known = pd.to_datetime(["1989-12-29", "1990-01-01", "1990-01-12", "1990-01-12"])
    src = pd.Series(range(4), index=dates)
    ref = pd.Timestamp("1989-12-31")
    early, rate = truncate(src, src, known, ref, pd.Timestamp("1990-01-01"))
    assert early.equals(src.iloc[:3]) and rate.equals(src.iloc[:2])
    early, rate = truncate(src, src, known, ref, pd.Timestamp("1990-01-12"))
    assert early.equals(src.iloc[:3]) and rate.equals(src.iloc[:3])


def test_all_joint_schedules():
    joint_prefixes()
