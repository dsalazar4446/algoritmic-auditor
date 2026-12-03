from __future__ import annotations

from hypothesis import given, settings, strategies as st
from hypothesis.stateful import Bundle, RuleBasedStateMachine, invariant, rule

from algorithms.reference_structures import AVLNode, AVLTree