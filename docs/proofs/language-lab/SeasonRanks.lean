import Std

namespace SeasonRanks

-- Pair order is unchanged by dividing exact integer sums by a shared positive length.
theorem equal_length (a b d : Nat) (hd : 0 < d) :
    a * d < b * d ↔ a < b := Nat.mul_lt_mul_right hd

-- A reversal is independent of which member is listed first.
theorem symmetry (a b c d : Nat) :
    ((a < b ∧ d < c) ∨ (b < a ∧ c < d)) ↔
    ((b < a ∧ c < d) ∨ (a < b ∧ d < c)) := or_comm

def flips (u v : Nat → Nat) (pairs : List (Nat × Nat)) :=
  pairs.filter fun (i,j) => decide (u i < u j) != decide (v i < v j)

theorem kendall_bound (u v : Nat → Nat) (pairs : List (Nat × Nat)) :
    (flips u v pairs).length ≤ pairs.length := List.length_filter_le _ _

theorem complete_window (lo hi y r : Nat)
    (left : lo + r ≤ y) (right : y + r ≤ hi) :
    lo ≤ y - r ∧ y + r ≤ hi ∧ y + r + 1 - (y - r) = 2*r + 1 := by omega

end SeasonRanks

namespace SeasonRanks
theorem mixture_bound (a b u v m : Nat) (ha : a ≤ m) (hb : b ≤ m) :
    u * a + v * b ≤ (u + v) * m := by
  rw [Nat.add_mul]
  exact Nat.add_le_add (Nat.mul_le_mul_left u ha) (Nat.mul_le_mul_left v hb)
end SeasonRanks
namespace SeasonRanks
theorem shared_weight (a b x y n k : Int) (hn : n ≠ 0)
    (hx : n*x = k*a) (hy : n*y = k*b) : x*b = y*a := by
  apply Int.eq_of_mul_eq_mul_left hn
  rw [← Int.mul_assoc, ← Int.mul_assoc, hx, hy]
  ac_rfl
end SeasonRanks
