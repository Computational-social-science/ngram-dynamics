import Std

namespace TemporalRank

-- Exact fixed-point units on the log scale. The two orientations cannot both
-- be called. Every state inside a strictly signed band has the same sign.
def positive (m h : Int) := 0 < m - h
def negative (m h : Int) := m + h < 0

theorem identified (m h z : Int) (inside : m - h ≤ z ∧ z ≤ m + h) :
    (positive m h → 0 < z) ∧ (negative m h → z < 0) := by
  unfold positive negative
  omega

theorem no_double_call (m h : Int) (width : 0 ≤ h) :
    ¬ (positive m h ∧ negative m h) := by
  unfold positive negative
  omega

theorem exchange (m h : Int) : positive m h ↔ negative (-m) h := by
  unfold positive negative
  omega

theorem touches_zero (m h : Int) (covers : m - h ≤ 0 ∧ 0 ≤ m + h) :
    ¬ positive m h ∧ ¬ negative m h := by
  unfold positive negative
  omega

-- The state transition itself is equivariant to reversing the pair.
theorem swap_step (level slope e d : Int) :
    (-level + -slope + -e, -slope + -d) =
    (-(level + slope + e), -(slope + d)) := by
  apply Prod.ext <;> simp only <;> omega

end TemporalRank
