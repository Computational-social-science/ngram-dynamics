import Std

namespace RankStudio

/-- With a new identity, compare it once with every existing identity. -/
def pairs : Nat → Nat
  | 0 => 0
  | n+1 => pairs n + n

theorem twice_pairs (n : Nat) : 2 * pairs n = n * (n-1) := by
  induction n with
  | zero => decide
  | succ n ih =>
    rw [pairs, Nat.mul_add, ih, Nat.succ_sub_one, Nat.succ_mul n n]
    cases n with
    | zero => decide
    | succ m =>
      rw [Nat.succ_sub_one, Nat.mul_succ (m+1) m]
      omega

example : pairs 4 = 6 := by decide
example : pairs 20 = 190 := by decide

theorem normalized_bound (n d : Nat) (h : d ≤ pairs n) :
    2*d ≤ n*(n-1) := by
  rw [← twice_pairs]
  exact Nat.mul_le_mul_left _ h

/-- Scale all annual fractions to a common power of ten first. -/
theorem gap_change (a b c d : Int) :
    (c-d) - (a-b) = (c-a) - (d-b) := by omega

theorem reversal (a b c d : Int) (old : a < b) (now : d < c) :
    0 < (c-a) - (d-b) := by omega

-- Even when both fractions decrease, their relative order can reverse.
example : (7:Int) < 9 ∧ (6:Int) > 5 ∧ (6:Int) < 7 ∧ (5:Int) < 9 := by decide

def shared (years : List Nat) (valid : Nat → Nat → Bool) (ids : List Nat) :=
  years.filter fun y => ids.all fun i => valid i y && valid i (y + 1)

theorem member_valid (years ids : List Nat) (valid : Nat → Nat → Bool)
    (i y : Nat) (hi : i ∈ ids) (hy : y ∈ shared years valid ids) :
    valid i y = true ∧ valid i (y + 1) = true :=
  Bool.and_eq_true_iff.mp (List.all_eq_true.mp (List.mem_filter.mp hy).2 i hi)

end RankStudio
