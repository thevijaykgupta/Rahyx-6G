"""UADCO-6G (provisional name): uncertainty-aware digital-twin-assisted cross-layer orchestration.

Phase-2 research extension. Nothing in the existing modules is modified; the baseline controllers
(A, B, C, D, D+, Dtw in controller.py / twin.py) remain the reference. See docs/UADCO_ALGORITHM.md.
"""
from modules.rahyx6g.uadco.uq import KalmanLoss, UncertainTwin, UQLinkView  # noqa: F401
from modules.rahyx6g.uadco.orchestrator import UADCOPolicy, TrustLCB  # noqa: F401
